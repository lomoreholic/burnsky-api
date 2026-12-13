"""Persist scheduler health without treating absent data as success."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3


class SchedulerMonitor:
    def __init__(self, path, now=None):
        self.path = path
        self.now = now or (lambda: datetime.now(timezone.utc))

    def _record(self, values):
        with closing(sqlite3.connect(self.path, timeout=5)) as connection, connection:
            connection.execute('CREATE TABLE IF NOT EXISTS scheduler_health (name TEXT PRIMARY KEY, value TEXT NOT NULL)')
            connection.executemany('INSERT OR REPLACE INTO scheduler_health (name, value) VALUES (?, ?)', values.items())

    def heartbeat(self):
        self._record({'last_heartbeat': self.now().isoformat()})

    def finish_run(self, saved, failed):
        values = {'last_run': self.now().isoformat(), 'last_saved': str(saved), 'last_failed': str(failed)}
        if saved and not failed:
            values['last_success'] = values['last_run']
        self._record(values)

    def snapshot(self, enabled=True):
        result = {'status': 'disabled' if not enabled else 'unknown', 'last_heartbeat': None,
                  'last_run': None, 'last_success': None, 'last_saved': None, 'last_failed': None}
        if not os.path.isfile(self.path):
            return result
        try:
            with closing(sqlite3.connect(Path(self.path).resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as connection:
                exists = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='scheduler_health'").fetchone()
                values = dict(connection.execute('SELECT name, value FROM scheduler_health')) if exists else {}
            for key in ('last_heartbeat', 'last_run', 'last_success'):
                result[key] = values.get(key)
            for key in ('last_saved', 'last_failed'):
                result[key] = int(values[key]) if key in values else None
            if enabled and result['last_heartbeat']:
                heartbeat = datetime.fromisoformat(result['last_heartbeat'])
                if heartbeat.tzinfo is None:
                    raise ValueError('Heartbeat must have a timezone')
                age = self.now() - heartbeat.astimezone(timezone.utc)
                result['status'] = 'active' if timedelta(0) <= age <= timedelta(minutes=3) else 'stale'
        except (sqlite3.Error, OSError, ValueError, TypeError):
            result['status'] = 'unavailable'
        return result
