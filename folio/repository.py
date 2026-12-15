"""SQLite demo persistence and authenticated Supabase REST data access."""
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
import requests
from .seed import INSTRUCTOR, CHAIR, OTHER, seed_records, DEFAULT_SPEC

TABLES = ('questions', 'blueprints', 'exams', 'profiles', 'pipeline_runs')
def now():
    return datetime.now(timezone.utc).isoformat()

class StorageError(RuntimeError):
    def __init__(self, message, status=503):
        super().__init__(message)
        self.status = status


class ClosingConnection(sqlite3.Connection):
    """sqlite's normal context manager commits but does not close the connection."""
    def __exit__(self, *error):
        try:
            return super().__exit__(*error)
        finally:
            self.close()

class LocalRepository:
    def __init__(self, file):
        self.file = str(file)
        Path(file).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute('create table if not exists documents (collection text, id text, owner_id text, payload text not null, primary key(collection,id))')
            db.execute('create table if not exists auth_sessions (id text primary key, payload text not null)')
            db.execute("create unique index if not exists local_question_prompt_owner on documents(owner_id, lower(trim(json_extract(payload,'$.prompt')))) where collection='questions'")
            exists = db.execute("select 1 from documents where collection='profiles'").fetchone()
        if not exists:
            for identity, name, role, email in [(INSTRUCTOR, 'Mara Santos', 'instructor', 'mara@demo.local'), (CHAIR, 'Dean Rivera', 'chair', 'dean@demo.local'), (OTHER, 'Leo Cruz', 'instructor', 'leo@demo.local')]:
                self.insert('profiles', {'id': identity, 'owner_id': identity, 'name': name, 'role': role, 'email': email})
            self.insert_many('questions', seed_records())
            self.insert('blueprints', {'owner_id': INSTRUCTOR, 'title': 'Python essentials', 'description': 'A balanced 12-item check of the core concepts.', 'specification': DEFAULT_SPEC})
    def connect(self):
        return sqlite3.connect(self.file, timeout=15, factory=ClosingConnection)
    def list(self, table, user):
        if table not in TABLES:
            raise StorageError('Unknown collection.')
        with self.connect() as db:
            rows = [json.loads(r[0]) for r in db.execute('select payload from documents where collection=?', (table,))]
        if table == 'profiles':
            return [r for r in rows if r['id'] == user['id']]
        return [r for r in rows if r['owner_id'] == user['id'] or user['role'] == 'chair']
    def profile(self, identity):
        with self.connect() as db:
            row = db.execute("select payload from documents where collection='profiles' and id=?", (identity,)).fetchone()
        if not row:
            return None
        profile = json.loads(row[0])
        profile.pop('password_hash', None)
        return profile

    def authenticate(self, email, password):
        from werkzeug.security import check_password_hash
        with self.connect() as db:
            rows = [json.loads(r[0]) for r in db.execute("select payload from documents where collection='profiles'")]
        return next((p for p in rows if p['email'].casefold() == email.casefold() and p.get('password_hash') and check_password_hash(p['password_hash'], password)), None)

    def register(self, name, email, password, role="instructor"):
        from werkzeug.security import generate_password_hash
        with self.connect() as db:
            db.execute('create table if not exists local_accounts(email text primary key, profile_id text not null)')
            identity = str(uuid.uuid4())
            try:
                db.execute('insert into local_accounts values (?,?)', (email.casefold(), identity))
                profile = {'id': identity, 'owner_id': identity, 'name': name, 'email': email.casefold(), 'role': role if role in ('student', 'instructor') else 'student', 'password_hash': generate_password_hash(password)}
                db.execute("insert into documents values ('profiles',?,?,?)", (identity, identity, json.dumps(profile)))
            except sqlite3.IntegrityError as error:
                raise StorageError('This email is already registered.', 409) from error
        return profile
    def insert_many(self, table, rows):
        if table not in TABLES:
            raise StorageError('Unknown collection.')
        results = [{'id': str(uuid.uuid4()), 'created_at': now(), **row} for row in rows]
        try:
            with self.connect() as db:
                db.executemany('insert into documents(collection,id,owner_id,payload) values(?,?,?,?)', [(table, row['id'], row['owner_id'], json.dumps(row)) for row in results])
        except sqlite3.IntegrityError as error:
            raise StorageError('A record with this identity or question prompt already exists. No rows were imported.', 409) from error
        return results
    def insert(self, table, row):
        return self.insert_many(table, [row])[0]
    def update(self, table, identity, data, user):
        if table not in TABLES:
            raise StorageError('Unknown collection.')
        with self.connect() as db:
            existing = db.execute('select payload from documents where collection=? and id=? and owner_id=?', (table, identity, user['id'])).fetchone()
            if not existing:
                raise StorageError('Record not found or not owned by this account.')
            result = {**json.loads(existing[0]), **data, 'updated_at': now()}
            db.execute('update documents set payload=? where collection=? and id=?', (json.dumps(result), table, identity))
        return result
    def save_session(self, identity, payload):
        with self.connect() as db:
            db.execute('insert or replace into auth_sessions values(?,?)', (identity, json.dumps(payload)))
    def get_session(self, identity):
        with self.connect() as db:
            row = db.execute('select payload from auth_sessions where id=?', (identity,)).fetchone()
        return json.loads(row[0]) if row else None
    def remove_session(self, identity):
        with self.connect() as db:
            db.execute('delete from auth_sessions where id=?', (identity,))

class SupabaseRepository:
    def __init__(self, url, key, access_token):
        self.url = url.rstrip('/')
        self.headers = {'apikey': key, 'Authorization': f'Bearer {access_token}', 'Content-Type': 'application/json', 'Prefer': 'return=representation'}
    def query(self, method, table, data=None, params=None):
        if table not in TABLES:
            raise StorageError('Unknown collection.')
        try:
            response = requests.request(method, f'{self.url}/rest/v1/folio_{table}', headers=self.headers, json=data, params=params, timeout=15)
        except requests.RequestException as error:
            raise StorageError('Could not reach Supabase. Check your connection.') from error
        if not response.ok:
            raise StorageError('The database could not complete this request. Check your schema and permissions.')
        return response.json() if response.content else []
    def list(self, table, user):
        # Range pagination avoids silently truncating a bank at Supabase's default row limit.
        rows, start = [], 0
        while True:
            page = self.query('GET', table, params={'select': '*', 'order': 'id.asc', 'offset': start, 'limit': 500})
            rows.extend(page)
            if len(page) < 500:
                return rows
            start += 500
    def insert_many(self, table, rows):
        return self.query('POST', table, rows)
    def insert(self, table, row):
        return self.insert_many(table, [row])[0]
    def update(self, table, identity, data, user):
        rows = self.query('PATCH', table, data, {'id': f'eq.{identity}', 'owner_id': f'eq.{user["id"]}'})
        if not rows:
            raise StorageError('Record not found or not owned by this account.')
        return rows[0]
