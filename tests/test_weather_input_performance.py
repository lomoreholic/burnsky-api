from datetime import datetime, timezone
from threading import Barrier
from unittest import TestCase
from unittest.mock import Mock

from modules.weather_inputs import WeatherInputService


class WeatherInputConcurrencyTests(TestCase):
    def test_independent_sources_start_before_weather_returns(self):
        started = Barrier(5, timeout=2)

        def optional_source():
            started.wait()
            return None

        def cached_source(key, fetch):
            if key == 'weather':
                started.wait()
            return {}

        service = WeatherInputService(cached_source, Mock(), Mock(), Mock(), Mock(), Mock(), Mock(),
            fetch_cloud_forecast=optional_source, fetch_visibility=optional_source,
            fetch_pressure=optional_source, fetch_air_quality=optional_source,
            now=lambda: datetime(2026, 12, 13, tzinfo=timezone.utc))
        result = service.prepare(0)
        self.assertEqual(result.target_weather['cloud_forecast_status'], 'unavailable')
        self.assertNotIn('pressure', result.target_weather)

    def test_source_exceptions_keep_their_existing_behavior(self):
        def fail():
            raise ValueError('bad data')

        service = WeatherInputService(lambda key, fetch: {}, Mock(), Mock(), Mock(), Mock(), Mock(), Mock(),
            fetch_cloud_forecast=fail, now=lambda: datetime(2026, 12, 13, tzinfo=timezone.utc))
        self.assertEqual(service.prepare(0).target_weather['cloud_forecast_status'], 'unavailable')
        service._fetch_visibility = fail
        with self.assertRaisesRegex(ValueError, 'bad data'):
            service.prepare(0)

    def test_invalid_horizon_does_not_start_network_requests(self):
        provider = Mock()
        service = WeatherInputService(Mock(), Mock(), Mock(), Mock(), Mock(), Mock(), Mock(),
            fetch_cloud_forecast=provider, fetch_visibility=provider, fetch_pressure=provider,
            fetch_air_quality=provider)
        with self.assertRaises(ValueError):
            service.prepare('invalid')
        provider.assert_not_called()
