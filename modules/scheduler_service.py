"""Background scheduling for persisted burnsky predictions."""

import os
import logging
import threading
import time

import schedule

logger = logging.getLogger(__name__)

class HourlyPredictionScheduler:
    """Run persisted predictions without coupling scheduler code to Flask globals."""

    def __init__(self, predict, save_prediction, clear_cache, enabled=True, sleep=time.sleep, capture_due=None, monitor=None):
        self._predict = predict
        self._save_prediction = save_prediction
        self._clear_cache = clear_cache
        self._enabled = enabled
        self._sleep = sleep
        self._started = False
        self._lock = threading.Lock()
        self._capture_due = capture_due
        self._monitor = monitor

    def _record(self, method, *args):
        if self._monitor:
            try:
                getattr(self._monitor, method)(*args)
            except Exception as error:
                logger.warning('Scheduler monitor recording failed: %s', error)

    def save_current_predictions(self):
        """Refresh cached inputs and persist the supported prediction horizons."""
        saved = 0
        failed = 0
        try:
            logger.info('Starting scheduled prediction batch')
            self._clear_cache()
            for prediction_type in ('sunset', 'sunrise'):
                for advance_hours in (0, 1, 2, 3, 6, 12):
                    try:
                        result = self._predict(prediction_type, advance_hours)
                        if result and result.get('burnsky_score') is not None:
                            saved_id = self._save_prediction(
                                prediction_type,
                                advance_hours,
                                result['burnsky_score'],
                                result.get('analysis_details', {}),
                                result.get('weather_data', {}),
                                result.get('warning_data', {})
                            )
                            if saved_id is None or saved_id is False:
                                failed += 1
                            else:
                                saved += 1
                        else:
                            failed += 1
                        self._sleep(0.5)
                    except Exception as error:
                        failed += 1
                        logger.warning('Prediction %s (+%s hours) failed: %s', prediction_type, advance_hours, error)
            logger.info('Scheduled prediction batch complete')
        except Exception as error:
            failed += 1
            logger.warning('Scheduled prediction batch failed: %s', error)
        finally:
            self._record('finish_run', saved, failed)

    def start(self):
        """Start one daemon scheduler outside the Flask debug reloader parent."""
        if not self._enabled:
            return False
        if (
            os.getenv('FLASK_DEBUG', os.getenv('FLASK_ENV', 'development')) == 'development'
            and os.getenv('WERKZEUG_RUN_MAIN') != 'true'
        ):
            logger.info('Skipping scheduler in debug reloader parent')
            return False

        with self._lock:
            if self._started:
                logger.info('Scheduler already started')
                return False
            self._started = True

        schedule.every().hour.at(':05').do(self.save_current_predictions)
        thread = threading.Thread(target=self._run, daemon=True)
        thread.start()
        logger.info('Hourly prediction scheduler started')
        return True

    def _run(self):
        while True:
            self._record('heartbeat')
            if self._capture_due:
                try:
                    self._capture_due()
                except Exception as error:
                    logger.warning('Forecast snapshot failed; will retry: %s', error)
            schedule.run_pending()
            time.sleep(60)
