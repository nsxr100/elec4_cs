"""Private PostgreSQL session storage, independent of the public data API."""
import json
import psycopg
from .repository import StorageError


class PostgresSessionStore:
    def __init__(self, url):
        self.url = url

    def connect(self):
        return psycopg.connect(self.url, sslmode='require', connect_timeout=10,
                               prepare_threshold=None)

    def save_session(self, identity, payload):
        try:
            with self.connect() as db:
                db.execute('DELETE FROM folio_private.auth_sessions WHERE expires_at <= now()')
                db.execute('''INSERT INTO folio_private.auth_sessions(id,payload,expires_at)
                    VALUES (%s,%s::jsonb,to_timestamp(%s)) ON CONFLICT(id)
                    DO UPDATE SET payload=excluded.payload,expires_at=excluded.expires_at''',
                           (identity, json.dumps(payload), payload['expires']))
        except psycopg.Error:
            raise StorageError('The sign-in session service is unavailable. Please try again.') from None

    def get_session(self, identity):
        try:
            with self.connect() as db:
                row = db.execute('''SELECT payload FROM folio_private.auth_sessions
                    WHERE id=%s AND expires_at > now()''', (identity,)).fetchone()
            return row[0] if row else None
        except psycopg.Error:
            raise StorageError('The sign-in session service is unavailable. Please try again.') from None

    def remove_session(self, identity):
        try:
            with self.connect() as db:
                db.execute('DELETE FROM folio_private.auth_sessions WHERE id=%s', (identity,))
        except psycopg.Error:
            raise StorageError('The sign-in session service is unavailable. Please try again.') from None
