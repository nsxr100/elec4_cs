"""Read-only cloud preflight: python -m scripts.check_deployment."""
import sys
from dotenv import load_dotenv
from folio.app import create_app
from folio.repository import StorageError
import requests
import psycopg


def main():
    load_dotenv()
    try:
        app = create_app({'START_NOTIFICATION_WORKER':False})
        if app.config['DATA_MODE'] != 'supabase':
            raise RuntimeError('Set DATA_MODE=supabase for the cloud preflight.')
        if len(app.config['SECRET_KEY']) < 32:
            raise RuntimeError('Use a SECRET_KEY of at least 32 random characters.')
        # No passwords, tokens, account data, or connection URLs are printed.
        response = requests.get(app.config['SUPABASE_URL'].rstrip('/')+'/auth/v1/health',
                                headers={'apikey':app.config['SUPABASE_PUBLISHABLE_KEY']}, timeout=15)
        if not response.ok:
            raise RuntimeError('Supabase Auth health check failed; verify URL and publishable key.')
        with app.extensions['session_store'].connect() as db:
            db.execute('SELECT id FROM folio_private.auth_sessions LIMIT 0')
            privileges = db.execute("""SELECT has_table_privilege(current_user,
                'folio_private.auth_sessions','SELECT,INSERT,UPDATE,DELETE')""").fetchone()
            if not privileges[0]:
                raise RuntimeError('Session-store permissions are missing; apply migration 003.')
            assessment = db.execute("SELECT has_table_privilege(current_user, 'folio_private.assessment_state','SELECT,UPDATE')").fetchone()
            if not assessment[0]:
                raise RuntimeError('Apply migration 004 for assessment storage.')
            db.execute('SELECT id FROM folio_private.assessment_state WHERE id=1')
        print('PASS: Supabase Auth reachable and private PostgreSQL session table accessible.')
        print('Next: verify schema, instructor/chair isolation, sample counts, and end-to-end workflows on the live URL.')
    except (RuntimeError, StorageError, psycopg.Error, requests.RequestException):
        print('Cloud preflight failed. Check required environment variables, network access, '
              'Supabase schema/migrations, and the session role credentials. No secrets were printed.',file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
