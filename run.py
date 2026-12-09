"""Local entry point. All server logic and test generation run in Python."""
import os
from dotenv import load_dotenv
load_dotenv(override=False)
from folio.app import create_app
from waitress import serve

app = create_app()
if __name__ == '__main__':
    host = os.getenv('HOST', '127.0.0.1')
    if app.config['DATA_MODE'] == 'demo' and host not in ('127.0.0.1', 'localhost', '::1'):
        raise SystemExit('Demo mode is local-only. Configure Supabase before sharing the app.')
    port = int(os.getenv('PORT', '5000'))
    print(f'Folio | {app.config["DATA_MODE"]} mode | http://{host}:{port}', flush=True)
    serve(app, host=host, port=port, threads=6)
