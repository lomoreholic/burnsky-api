import os
import io
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from modules.scheduler_monitor import SchedulerMonitor
from modules.scheduler_service import HourlyPredictionScheduler
from modules import database, feedback


class SchedulerMonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(Path(self.temp.name) / 'history.db')
        self.now = datetime(2026, 12, 13, tzinfo=timezone.utc)
        self.monitor = SchedulerMonitor(self.path, now=lambda: self.now)

    def test_missing_database_is_not_created_and_disabled_is_distinct(self):
        self.assertEqual(self.monitor.snapshot()['status'], 'unknown')
        self.assertEqual(self.monitor.snapshot(False)['status'], 'disabled')
        self.assertFalse(Path(self.path).exists())

    def test_heartbeat_and_runs_persist_with_stale_and_partial_failure(self):
        self.monitor.heartbeat()
        self.monitor.finish_run(12, 0)
        self.monitor.finish_run(11, 1)
        readback = SchedulerMonitor(self.path, now=lambda: self.now + timedelta(minutes=4)).snapshot()
        self.assertEqual(readback['status'], 'stale')
        self.assertEqual((readback['last_saved'], readback['last_failed']), (11, 1))
        self.assertEqual(readback['last_success'], self.now.isoformat())
        self.assertEqual(self.monitor.snapshot()['status'], 'active')
        self.assertEqual(self.monitor.snapshot(False)['status'], 'disabled')

    def test_corrupt_database_is_unavailable_not_empty(self):
        Path(self.path).write_text('not a database')
        self.assertEqual(self.monitor.snapshot()['status'], 'unavailable')

    def test_partial_batch_records_failed_save_and_monitor_failure_is_nonfatal(self):
        monitor = Mock()
        monitor.finish_run.side_effect = RuntimeError('monitor offline')
        save = Mock(side_effect=[None, False] + [1] * 10)
        scheduler = HourlyPredictionScheduler(lambda *_: {'burnsky_score': 0}, save, lambda: None,
                                              sleep=lambda _: None, monitor=monitor)
        scheduler.save_current_predictions()
        self.assertEqual(save.call_count, 12)
        monitor.finish_run.assert_called_once_with(10, 2)

    def test_configured_path_and_disabled_scheduler_are_shared(self):
        env = os.environ.copy()
        env.update(PREDICTION_HISTORY_DB=self.path, HOURLY_SAVE_ENABLED='false')
        code = ('from modules import config, database, feedback; '
                'assert config.PREDICTION_HISTORY_DB == database.PREDICTION_HISTORY_DB == feedback.PREDICTION_HISTORY_DB; '
                'assert config.PREDICTION_HISTORY_DB == __import__("os").environ["PREDICTION_HISTORY_DB"]; '
                'assert config.HOURLY_SAVE_ENABLED is False')
        subprocess.run([sys.executable, '-c', code], env=env, check=True)

    def test_database_save_and_feedback_failure_work_with_cp950_stdout(self):
        output = io.TextIOWrapper(io.BytesIO(), encoding='cp950')
        with patch.object(database, 'PREDICTION_HISTORY_DB', self.path), patch('sys.stdout', output):
            database.init_prediction_history_db()
            saved_id = database.save_prediction_to_history('sunset', 3, 70, {}, {}, {})
        self.assertIsNotNone(saved_id)
        with patch.object(feedback, 'PREDICTION_HISTORY_DB', str(Path(self.temp.name) / 'missing' / 'db')):
            result = feedback.calculate_real_accuracy()
        self.assertEqual(result['status'], 'error')
        self.assertIsNone(result['feedback_count'])


if __name__ == '__main__':
    unittest.main()
