import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class HistoryIntegrationTests(unittest.TestCase):
    def test_real_app_uses_configured_database_and_redirects_dashboard(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            db = str(Path(directory) / 'history.db')
            env = os.environ.copy()
            env.update(PYTHONPATH=str(root), PYTHONIOENCODING='utf-8', PREDICTION_HISTORY_DB=db,
                       HOURLY_SAVE_ENABLED='false', FLASK_ENV='production', FLASK_DEBUG='0')
            code = '''
import app
from modules import feedback, history
assert app.PREDICTION_HISTORY_DB == feedback.PREDICTION_HISTORY_DB == history.PREDICTION_HISTORY_DB
assert app.assessment_store.path == app.PREDICTION_HISTORY_DB
assert app.save_prediction_to_history('sunset', 3, 73, {'humidity': 75}, {}, {})
client = app.app.test_client()
old = client.get('/burnsky-dashboard')
assert old.status_code == 301 and old.location == '/prediction-history'
page = client.get('/prediction-history')
assert page.status_code == 200 and b'verificationSection' in page.data
health = client.get('/api/scheduler-health').get_json()
assert health['status'] == 'disabled'
dashboard = client.get('/api/burnsky-dashboard-data')
assert dashboard.status_code == 200 and dashboard.get_json()['data_source'] == 'prediction_history'
assert dashboard.get_json()['statistics']['total_warnings'] == 1
assert '75%' in dashboard.get_json()['insights']['humidity']
'''
            result = subprocess.run([sys.executable, '-c', code], cwd=directory, env=env,
                                    capture_output=True, text=True, encoding='utf-8', timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
