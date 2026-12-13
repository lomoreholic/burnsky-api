import ast
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from flask import Flask, jsonify, request
from flask_caching import Cache

from hko_webcam_fetcher import RealTimeWebcamMonitor


def camera(level, score):
    return {'location': '測試', 'region': '新界', 'analysis': {
        'sunset_potential': {'level': level, 'score': score, 'factors': {}}}}


class WebcamAvailabilityTests(unittest.TestCase):
    def test_monitor_averages_only_applicable_scores(self):
        monitor = RealTimeWebcamMonitor()
        image = {'location_name': '測試', 'direction': 'West', 'image': object(), 'capture_time': datetime.now()}
        monitor.fetcher = SimpleNamespace(WEBCAM_LOCATIONS={'one': {}, 'two': {}, 'three': {}},
            fetch_multiple_webcams=Mock(return_value={'one': image, 'two': image, 'three': image}),
            get_best_sunset_webcams=Mock(return_value=[]))
        monitor.analyzer = SimpleNamespace(analyze_sky_conditions=Mock(side_effect=[
            camera('very_poor', 0)['analysis'], camera('good', 60)['analysis'],
            camera('night_observation', 0)['analysis']]))
        self.assertEqual(monitor.get_current_conditions()['overall_sunset_potential'], 30)
        monitor.analyzer.analyze_sky_conditions.side_effect = [camera('too_dark', 0)['analysis']] * 3
        self.assertIsNone(monitor.get_current_conditions()['overall_sunset_potential'])

    def test_route_preserves_zero_and_marks_night_and_missing_values(self):
        tree = ast.parse(Path('app.py').read_text(encoding='utf-8-sig'))
        method = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                      and node.name == 'get_current_webcam_conditions')
        method.decorator_list = []
        monitor = Mock(get_current_conditions=Mock(return_value={'status': 'success',
            'overall_sunset_potential': 0, 'individual_analyses': {
                'zero': camera('very_poor', 0), 'night': camera('night_observation', 0),
                'missing': {'analysis': {}}}}))
        scope = {'request': request, 'jsonify': jsonify, 'datetime': datetime, 'webcam_monitor': monitor}
        exec(compile(ast.Module(body=[method], type_ignores=[]), 'app.py', 'exec'), scope)
        app = Flask(__name__)
        app.add_url_rule('/camera', view_func=scope['get_current_webcam_conditions'])
        client = app.test_client()
        data = client.get('/camera').get_json()
        self.assertEqual(data['webcam_data']['zero']['analysis']['sunset_potential'], 0)
        self.assertEqual(data['webcam_data']['zero']['analysis']['status'], 'success')
        self.assertIsNone(data['webcam_data']['night']['analysis']['sunset_potential'])
        self.assertEqual(data['webcam_data']['night']['analysis']['status'], 'not_applicable')
        self.assertIsNone(data['webcam_data']['missing']['analysis']['cloud_coverage'])
        monitor.get_current_conditions.return_value = {'status': 'error'}
        failed = client.get('/camera')
        self.assertEqual(failed.status_code, 503)
        self.assertIsNone(failed.get_json()['overall_sunset_potential'])

    def test_failed_camera_requests_are_not_cached(self):
        tree = ast.parse(Path('app.py').read_text(encoding='utf-8-sig'))
        method = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                      and node.name == 'get_current_webcam_conditions')
        app = Flask(__name__)
        cache = Cache(app, config={'CACHE_TYPE': 'SimpleCache'})
        monitor = Mock(get_current_conditions=Mock(side_effect=[{'status': 'error'},
            {'status': 'success', 'overall_sunset_potential': 60,
             'individual_analyses': {'good': camera('good', 60)}}]))
        scope = {'app': app, 'flask_cache': cache, 'request': request, 'jsonify': jsonify,
                 'datetime': datetime, 'webcam_monitor': monitor}
        exec(compile(ast.Module(body=[method], type_ignores=[]), 'app.py', 'exec'), scope)
        client = app.test_client()
        self.assertEqual(client.get('/api/webcam/current').status_code, 503)
        self.assertEqual(client.get('/api/webcam/current').status_code, 200)
        self.assertEqual(client.get('/api/webcam/current').status_code, 200)
        self.assertEqual(monitor.get_current_conditions.call_count, 2)


if __name__ == '__main__':
    unittest.main()
