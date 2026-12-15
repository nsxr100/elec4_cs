"""Private assessment persistence. All transitions serialize across workers."""
import json
import sqlite3
from contextlib import contextmanager, closing
from .repository import StorageError


class AssessmentStore:
    def __init__(self, file=None, url=None):
        self.file, self.url = str(file) if file else None, url
        if self.file:
            with closing(sqlite3.connect(self.file)) as db:
                db.execute('CREATE TABLE IF NOT EXISTS assessment_state (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
                db.execute("INSERT OR IGNORE INTO assessment_state VALUES (1, '{}')")
                db.commit()

    @contextmanager
    def transaction(self):
        if self.url:
            import psycopg
            try:
                with psycopg.connect(self.url, sslmode='require', connect_timeout=10, prepare_threshold=None) as db:
                    row = db.execute('SELECT payload FROM folio_private.assessment_state WHERE id=1 FOR UPDATE').fetchone()
                    if not row:
                        raise StorageError('Apply Folio migration 004 before using assessments.')
                    state = row[0]
                    yield state
                    db.execute('UPDATE folio_private.assessment_state SET payload=%s::jsonb WHERE id=1', (json.dumps(state),))
            except psycopg.Error:
                raise StorageError('Assessment storage is unavailable. Check migration 004 and the private database connection.') from None
        else:
            db = sqlite3.connect(self.file, timeout=15)
            try:
                db.execute('BEGIN IMMEDIATE')
                state = json.loads(db.execute('SELECT payload FROM assessment_state WHERE id=1').fetchone()[0])
                yield state
                db.execute('UPDATE assessment_state SET payload=? WHERE id=1', (json.dumps(state),))
                db.commit()
            except BaseException:
                db.rollback()
                raise
            finally:
                db.close()
