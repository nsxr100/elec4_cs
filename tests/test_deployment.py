import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import psycopg
from folio.app import create_app
from folio.sessions import PostgresSessionStore
from folio.repository import StorageError


class DeploymentTests(unittest.TestCase):
    def config(self, directory):
        return {'TESTING': True, 'DATA_MODE': 'supabase', 'DATA_DIR': directory,
                'SECRET_KEY': 'test-deployment-secret-only-32-characters',
                'SUPABASE_URL': 'https://example.supabase.co',
                'SUPABASE_PUBLISHABLE_KEY': 'sb_publishable_test',
                'SESSION_DATABASE_URL': 'postgresql://folio_session_runtime:fake@localhost/postgres'}

    def test_cloud_needs_durable_sessions_and_does_not_seed_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            config = self.config(directory)
            config['SESSION_DATABASE_URL'] = ''
            with self.assertRaisesRegex(RuntimeError, 'SESSION_DATABASE_URL'):
                create_app(config)
            config['SESSION_DATABASE_URL'] = self.config(directory)['SESSION_DATABASE_URL']
            app = create_app(config)
            self.assertIsInstance(app.extensions['session_store'], PostgresSessionStore)
            self.assertFalse((Path(directory)/'folio.sqlite').exists())
            self.assertEqual(app.test_client().get('/health').status_code, 200)

    def test_sessions_parameterize_values_and_hide_database_errors(self):
        store = PostgresSessionStore('postgresql://secret-not-for-display@localhost/db')
        connection = MagicMock()
        connection.__enter__.return_value = connection
        connection.execute.return_value.fetchone.return_value = ({'user_id':'owner'},)
        with patch('folio.sessions.psycopg.connect', return_value=connection) as connect:
            self.assertEqual(store.get_session('opaque-id'), {'user_id':'owner'})
            connect.assert_called_with(store.url, sslmode='require', connect_timeout=10, prepare_threshold=None)
            self.assertEqual(connection.execute.call_args.args[1], ('opaque-id',))
            store.save_session('opaque-id', {'user_id':'owner', 'expires':1234})
            self.assertEqual(connection.execute.call_args.args[1][0], 'opaque-id')
            store.remove_session('opaque-id')
        with patch('folio.sessions.psycopg.connect', side_effect=psycopg.OperationalError('secret-not-for-display')):
            for action in (lambda:store.get_session('id'), lambda:store.remove_session('id'),
                           lambda:store.save_session('id', {'expires':1234})):
                with self.assertRaises(StorageError) as caught:
                    action()
                self.assertNotIn('secret-not-for-display', str(caught.exception))

    def test_cloud_login_uses_postgres_and_cookie_contains_no_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            app = create_app(self.config(directory))
            client = app.test_client()
            client.get('/login')
            with client.session_transaction() as state:
                token = state['csrf']
            response = MagicMock()
            response.ok=True
            response.content=b'{}'
            response.json.return_value={'access_token':'private-access-token', 'refresh_token':'private-refresh-token',
                                        'expires_in':3600,'user':{'id':'cloud-user'}}
            with patch('folio.app.requests.request',return_value=response), patch.object(app.extensions['session_store'], 'save_session') as save:
                result=client.post('/login',data={'csrf':token,'email':'teacher@example.com','password':'example-test-password'})
                self.assertEqual(result.status_code,302)
                self.assertEqual(save.call_args.args[1]['access_token'],'private-access-token')
            with client.session_transaction() as state:
                self.assertIn('sid',state)
                self.assertNotIn('access_token',state)
                self.assertNotIn('refresh_token',state)
