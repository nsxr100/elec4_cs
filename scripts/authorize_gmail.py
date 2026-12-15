"""Authorize one Gmail sender locally; save its refresh token without sending mail."""
import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import re
import secrets
import time
from urllib.parse import parse_qs, urlencode, urlsplit

from dotenv import dotenv_values, set_key
import requests

ROOT = Path(__file__).resolve().parents[1]
SCOPE = 'https://www.googleapis.com/auth/gmail.send'


def settings():
    values = dotenv_values(ROOT / '.env')
    required = ('GMAIL_CLIENT_ID', 'GMAIL_CLIENT_SECRET', 'GMAIL_SENDER')
    missing = [key for key in required if not (values.get(key) or '').strip()]
    if missing:
        raise ValueError('Fill these fields in the actual .env first: ' + ', '.join(missing))
    if values['GMAIL_CLIENT_ID'] == values['GMAIL_CLIENT_SECRET']:
        raise ValueError('The client secret must be different from the client ID. Use client_secret from the downloaded JSON.')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', values['GMAIL_SENDER']):
        raise ValueError('GMAIL_SENDER must be the complete sender email address.')
    return values


def save_token(token):
    if not isinstance(token, str) or not token or any(c in token for c in '\r\n\0'):
        raise ValueError('Google did not return a valid refresh token.')
    # python-dotenv rewrites through a temporary file and preserves other settings.
    set_key(str(ROOT / '.env'), 'GMAIL_REFRESH_TOKEN', token, quote_mode='always')


def authorize(values):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    outcome = {'done': False, 'ok': False}
    redirect = ''

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Never log callback URLs, authorization codes or tokens.

        def reply(self, status, message):
            self.send_response(status)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(message.encode())

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path != '/':
                return self.reply(404, 'Not found.')
            query = parse_qs(url.query)
            received_state = query.get('state', [''])[0]
            if not secrets.compare_digest(received_state, state):
                return self.reply(400, 'Invalid authorization state. Use the link printed by the helper.')
            outcome['done'] = True
            if query.get('error') or not query.get('code'):
                print('Authorization was cancelled or denied. No settings changed.')
                return self.reply(400, 'Authorization was cancelled. You may close this page.')
            try:
                response = requests.post('https://oauth2.googleapis.com/token', data={
                    'client_id': values['GMAIL_CLIENT_ID'],
                    'client_secret': values['GMAIL_CLIENT_SECRET'],
                    'code': query['code'][0],
                    'code_verifier': verifier,
                    'redirect_uri': redirect,
                    'grant_type': 'authorization_code',
                }, timeout=(5, 20))
                if not response.ok:
                    raise ValueError('Google could not exchange the code. Check the Desktop client ID and secret, then rerun.')
                result = response.json()
                if SCOPE not in result.get('scope', '').split():
                    raise ValueError('Gmail sending permission was not granted. Rerun and allow the sending permission.')
                if not result.get('refresh_token'):
                    raise ValueError('No refresh token returned. Rerun and authorize offline access for the sender account.')
                save_token(result['refresh_token'])
                outcome['ok'] = True
                print('GMAIL_REFRESH_TOKEN saved in the actual cs_py .env. No email was sent.')
                print('Mail mode was not changed. Keep NOTIFICATION_MAIL_MODE=disabled during setup.')
                self.reply(200, 'Folio Gmail authorization saved locally. You may close this page. No email was sent.')
            except (requests.RequestException, OSError, ValueError, TypeError):
                print('Authorization could not be completed. Check connectivity, the Desktop client credentials, and the gmail.send permission; then rerun. No secrets displayed.')
                self.reply(400, 'Authorization could not be completed. Check the local terminal and try again.')

    with HTTPServer(('127.0.0.1', 0), Callback) as server:
        redirect = f'http://127.0.0.1:{server.server_port}/'
        server.timeout = 1
        params = {'client_id': values['GMAIL_CLIENT_ID'], 'redirect_uri': redirect,
                  'response_type': 'code', 'scope': SCOPE, 'access_type': 'offline',
                  'prompt': 'consent', 'login_hint': values['GMAIL_SENDER'],
                  'state': state, 'code_challenge': challenge, 'code_challenge_method': 'S256'}
        print('Open this link on THIS computer and sign in with the Gmail account in GMAIL_SENDER:')
        print('https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(params), flush=True)
        print('Leave this terminal running until authorization finishes (maximum 10 minutes).', flush=True)
        deadline = time.monotonic() + 600
        while not outcome['done'] and time.monotonic() < deadline:
            server.handle_request()
        if not outcome['done']:
            print('Authorization timed out. Run the command again when ready.')
        return outcome['ok']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check required fields without contacting Google or displaying credentials.')
    args = parser.parse_args()
    try:
        values = settings()
        if args.check:
            print('Required Gmail fields are present. No external request or email sent.')
            return 0
        return 0 if authorize(values) else 1
    except ValueError as error:
        print(str(error))
        return 1
    except KeyboardInterrupt:
        print('\nAuthorization stopped. No email was sent.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
