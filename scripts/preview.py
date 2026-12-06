"""Temporary local data for screenshots; no production or normal demo data changes."""
import tempfile
from pathlib import Path
from waitress import serve
from folio.app import create_app
from scripts.seed import seed
with tempfile.TemporaryDirectory() as directory:
    app=create_app({'DATA_MODE':'demo','DATA_DIR':directory,'SECRET_KEY':'isolated-visual-qa-only'})
    repo=app.extensions['repository']
    seed(repo)
    print('Isolated Folio QA: http://127.0.0.1:5001',flush=True)
    serve(app,host='127.0.0.1',port=5001)
