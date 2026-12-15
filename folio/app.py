import csv
import io
import os
import json
import secrets
import time
import base64
from functools import wraps
from pathlib import Path
from collections import Counter, defaultdict
from datetime import timedelta
import requests
from flask import Flask, render_template, request, redirect, url_for, session, g, flash, abort, Response, send_from_directory
from .repository import LocalRepository, SupabaseRepository, StorageError, now
from .generator import TestGenerator, ValidationError, validate_question, validate_specification, clean_text, integer, DIFFICULTIES
from .sessions import PostgresSessionStore
from .seed import INSTRUCTOR, CHAIR, DEFAULT_SPEC

def create_app(config=None):
    root = Path(__file__).resolve().parents[1]
    app = Flask(__name__, template_folder=str(root/'templates'), static_folder=str(root/'static'))
    app.config.update(DATA_MODE=os.getenv('DATA_MODE', 'demo'), DATA_DIR=os.getenv('DATA_DIR') or str(root/'data'), SESSION_DATABASE_URL=os.getenv('SESSION_DATABASE_URL', ''), SECRET_KEY=os.getenv('SECRET_KEY'), SUPABASE_URL=os.getenv('SUPABASE_URL', ''), SUPABASE_PUBLISHABLE_KEY=os.getenv('SUPABASE_PUBLISHABLE_KEY', ''), MAX_CONTENT_LENGTH=512*1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE') == '1', PERMANENT_SESSION_LIFETIME=timedelta(hours=8), TESTING=False)
    if config:
        app.config.update(config)
    if app.config['DATA_MODE'] not in ('demo', 'supabase'):
        raise RuntimeError('DATA_MODE must be demo or supabase.')
    data_dir = Path(app.config['DATA_DIR'])
    data_dir.mkdir(parents=True, exist_ok=True)
    if not app.config['SECRET_KEY']:
        if app.config['DATA_MODE'] == 'supabase':
            raise RuntimeError('Set SECRET_KEY to a long random value before using Supabase mode.')
        secret_file = data_dir/'session.key'
        if not secret_file.exists():
            secret_file.write_text(secrets.token_hex(32))
        app.config['SECRET_KEY'] = secret_file.read_text()
    key = app.config['SUPABASE_PUBLISHABLE_KEY']
    if app.config['DATA_MODE'] == 'supabase':
        if not app.config['SUPABASE_URL'].startswith('https://') or not key:
            raise RuntimeError('Supply a Supabase HTTPS URL and publishable/anon key.')
        if key.startswith('sb_secret_'):
            raise RuntimeError('Never use a Supabase secret/service-role key.')
        if key.count('.') == 2:
            try:
                payload = json.loads(base64.urlsafe_b64decode(key.split('.')[1] + '==='))
                if payload.get('role') == 'service_role':
                    raise RuntimeError('Use the anon key, not service_role.')
            except (ValueError, KeyError):
                raise RuntimeError('Invalid Supabase key.')
    if app.config['DATA_MODE'] == 'supabase' and not app.config['SESSION_DATABASE_URL']:
        raise RuntimeError('Set SESSION_DATABASE_URL to the private PostgreSQL session store.')
    local = LocalRepository(data_dir/'folio.sqlite') if app.config['DATA_MODE'] == 'demo' else None
    session_store = local if local else PostgresSessionStore(app.config['SESSION_DATABASE_URL'])
    app.extensions['repository'] = local
    app.extensions['session_store'] = session_store
    login_attempts = defaultdict(list)

    def cloud_auth(endpoint, data=None, method='POST', token=None):
        headers = {'apikey': key, 'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = f'Bearer {token}'
        try:
            response = requests.request(method, f'{app.config["SUPABASE_URL"].rstrip("/")}/auth/v1/{endpoint}', json=data, headers=headers, timeout=15)
        except requests.RequestException as error:
            raise StorageError('Unable to reach the sign-in service. Please try again.') from error
        if not response.ok:
            try:
                details = response.json()
            except ValueError:
                raise StorageError('The sign-in service returned an unexpected response. Please try again.')
            message = details.get('msg') or details.get('error_description') or 'Sign-in failed. Check your details.'
            raise ValidationError(message)
        return response.json() if response.content else {}

    @app.before_request
    def prepare():
        g.user, g.repo = None, local
        session.setdefault('csrf', secrets.token_hex(32))
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE') and not secrets.compare_digest(session['csrf'], request.headers.get('X-CSRF-Token', request.form.get('csrf', ''))):
            abort(400, 'The form expired. Reload the page and try again.')
        sid = session.get('sid')
        saved = session_store.get_session(sid) if sid else None
        if saved and saved.get('expires', 0) > time.time():
            if app.config['DATA_MODE'] == 'demo':
                g.user = local.profile(saved['user_id'])
            else:
                try:
                    if saved.get('token_expires', 0) < time.time() + 60:
                        tokens = cloud_auth('token?grant_type=refresh_token', {'refresh_token': saved['refresh_token']})
                        saved.update(access_token=tokens['access_token'], refresh_token=tokens['refresh_token'], token_expires=time.time()+tokens['expires_in'])
                        session_store.save_session(sid, saved)
                    auth_user = cloud_auth('user', method='GET', token=saved['access_token'])
                    g.repo = SupabaseRepository(app.config['SUPABASE_URL'], key, saved['access_token'])
                    profiles = g.repo.query('GET', 'profiles', params={'id': f'eq.{auth_user["id"]}', 'select': '*'})
                    g.user = profiles[0] if profiles else None
                except (StorageError, ValidationError):
                    flash('Your session could not be verified. Please sign in again.', 'error')
                    session_store.remove_session(sid)
                    session.pop('sid', None)
        elif sid:
            session_store.remove_session(sid)
            session.pop('sid', None)

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        if request.endpoint != 'static':
            response.headers['Cache-Control'] = 'no-store'
        return response

    def protected(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not g.user:
                if request.path.startswith('/api/'):
                    return {'error': 'Please sign in.'}, 401
                return redirect(url_for('login'))
            if g.user['role'] == 'student' and request.endpoint not in ('learning', 'attempt_page', 'assessment_action', 'student_chat', 'trivia_play', 'trivia_answer', 'learning_report_pdf', 'student_trivia_page'):
                if request.endpoint == 'dashboard':
                    return redirect(url_for('learning'))
                abort(403, 'Student accounts use the Assessments workspace.')
            return view(*args, **kwargs)
        return wrapper

    def rows(table):
        return g.repo.list(table, g.user)
    def record(table, identity, own=False):
        item = next((x for x in rows(table) if x['id'] == identity), None)
        if not item:
            abort(404)
        if own and item['owner_id'] != g.user['id']:
            abort(403)
        return item
    def establish(user_id, tokens=None):
        if session.get('sid'):
            session_store.remove_session(session['sid'])
        session.clear()
        session['csrf'] = secrets.token_hex(32)
        session['sid'] = secrets.token_urlsafe(32)
        session.permanent = True
        payload = {'user_id': user_id, 'expires': time.time()+8*3600}
        if tokens:
            payload.update(access_token=tokens['access_token'], refresh_token=tokens['refresh_token'], token_expires=time.time()+tokens.get('expires_in', 3600))
        session_store.save_session(session['sid'], payload)

    @app.context_processor
    def common():
        return {'user': g.user, 'mode': app.config['DATA_MODE'], 'csrf': session.get('csrf'), 'difficulties': DIFFICULTIES, 'letters': 'ABCD', 'nav': request.endpoint}
    @app.template_filter('prettydate')
    def prettydate(value):
        from datetime import datetime
        try:
            return datetime.fromisoformat(value).strftime('%b %d, %Y')
        except (TypeError, ValueError):
            return value

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            try:
                address = request.remote_addr
                login_attempts[address] = [t for t in login_attempts[address] if t > time.time()-300]
                if len(login_attempts[address]) >= 15:
                    return render_template('login.html', error='Too many attempts. Please wait five minutes.'), 429
                login_attempts[address].append(time.time())
                if app.config['DATA_MODE'] == 'demo':
                    if request.form.get('action') in ('signup', 'login'):
                        email = clean_text(request.form.get('email'), 'Email', 254)
                        password = clean_text(request.form.get('password'), 'Password', 256)
                        if '@' not in email or len(password) < 8:
                            raise ValidationError('Use a valid email and a password of at least eight characters.')
                        user = local.register(clean_text(request.form.get('name'), 'Name', 100), email, password, request.form.get('account_role', 'instructor')) if request.form.get('action') == 'signup' else local.authenticate(email, password)
                        if not user:
                            raise ValidationError('Email or password is incorrect.')
                        establish(user['id'])
                    else:
                        role = request.form.get('role')
                        if role not in ('instructor', 'chair'):
                            raise ValidationError('Choose a demo account.')
                        establish(CHAIR if role == 'chair' else INSTRUCTOR)
                else:
                    email = clean_text(request.form.get('email'), 'Email', 254)
                    password = clean_text(request.form.get('password'), 'Password', 256)
                    if request.form.get('action') == 'signup':
                        name = clean_text(request.form.get('name'), 'Full name', 100)
                        result = cloud_auth('signup', {'email': email, 'password': password, 'data': {'name': name, 'role': 'student' if request.form.get('account_role') == 'student' else 'instructor'}})
                        if not result.get('access_token'):
                            flash('Check your confirmation email, then return here to sign in.', 'success')
                            return redirect(url_for('login'))
                    else:
                        result = cloud_auth('token?grant_type=password', {'email': email, 'password': password})
                    establish(result['user']['id'], result)
                return redirect(url_for('dashboard'))
            except (ValidationError, StorageError) as error:
                return render_template('login.html', error=str(error)), 400
        return render_template('login.html')

    @app.post('/logout')
    def logout():
        if session.get('sid'):
            saved = session_store.get_session(session['sid'])
            if saved and saved.get('access_token'):
                try:
                    cloud_auth('logout', token=saved['access_token'])
                except (StorageError, ValidationError):
                    pass
            session_store.remove_session(session['sid'])
        session.clear()
        return redirect(url_for('login'))

    @app.get('/')
    @protected
    def dashboard():
        questions, exams, blueprints = rows('questions'), rows('exams'), rows('blueprints')
        active = [q for q in questions if q['active']]
        counts = Counter(q['difficulty'] for q in active)
        topic_counts = Counter(q['topic'] for q in active)
        recent = sorted(exams, key=lambda e: e['created_at'], reverse=True)[:4]
        return render_template('dashboard.html', questions=active, exams=exams, blueprints=blueprints, counts=counts, topic_counts=topic_counts, recent=recent)

    @app.get('/bank')
    @protected
    def bank():
        questions = rows('questions')
        topics = sorted({q['topic'] for q in questions})
        q, topic, difficulty, status = (request.args.get(x, '') for x in ('q', 'topic', 'difficulty', 'status'))
        filtered = [x for x in questions if (not q or q.casefold() in x['prompt'].casefold()) and (not topic or x['topic']==topic) and (not difficulty or x['difficulty']==difficulty) and (x['active'] if status!='archived' else not x['active'])]
        return render_template('bank.html', questions=filtered, topics=topics, q=q, topic=topic, difficulty=difficulty, status=status, total=len(questions))

    @app.route('/questions/new', methods=['GET','POST'])
    @app.route('/questions/<identity>/edit', methods=['GET','POST'])
    @protected
    def question_form(identity=None):
        value = record('questions', identity, own=True) if identity else {'topic':'', 'difficulty':'easy', 'prompt':'', 'options':['']*4, 'correct':0, 'explanation':''}
        error = None
        if request.method == 'POST':
            submitted = {k: request.form.get(k, '') for k in ('topic','difficulty','prompt','correct','explanation')}
            submitted['options'] = [request.form.get(f'option_{i}', '') for i in range(4)]
            value = {**value, **submitted}
            try:
                data = validate_question(submitted)
                existing = rows('questions')
                data['topic'] = next((q['topic'] for q in existing if q['topic'].casefold()==data['topic'].casefold()), data['topic'])
                if any(q['id'] != identity and q['prompt'].casefold() == data['prompt'].casefold() for q in existing):
                    raise ValidationError('This question is already in the bank. Edit the existing item instead.')
                if identity:
                    g.repo.update('questions', identity, data, g.user)
                else:
                    g.repo.insert('questions', {**data, 'owner_id':g.user['id'], 'active':True})
                flash('Question saved to your item bank.', 'success')
                return redirect(url_for('bank'))
            except (ValidationError, StorageError) as problem:
                error = str(problem)
        return render_template('question_form.html', value=value, editing=bool(identity), topics=sorted({q['topic'] for q in rows('questions')}), error=error), 400 if error else 200

    @app.post('/questions/<identity>/archive')
    @protected
    def archive(identity):
        q = record('questions', identity, own=True)
        g.repo.update('questions', identity, {'active':not q['active']}, g.user)
        flash('Question restored.' if not q['active'] else 'Question archived. Existing tests are unchanged.', 'success')
        return redirect(url_for('bank'))

    @app.route('/bank/import', methods=['GET','POST'])
    @protected
    def import_csv():
        error = None
        if request.method == 'POST':
            try:
                uploaded = request.files.get('file')
                if not uploaded or not uploaded.filename.lower().endswith('.csv'):
                    raise ValidationError('Choose a UTF-8 CSV file.')
                text = uploaded.read().decode('utf-8-sig')
                reader = csv.DictReader(io.StringIO(text))
                required = ['topic','difficulty','prompt','option_a','option_b','option_c','option_d','answer','explanation']
                if not reader.fieldnames or not set(required).issubset(reader.fieldnames):
                    raise ValidationError('The CSV is missing required column headers. Download the template below.')
                existing = {q['prompt'].strip().casefold() for q in rows('questions')}
                topic_names = {q['topic'].casefold():q['topic'] for q in rows('questions')}
                new_rows, seen = [], set()
                for line, row in enumerate(reader, 2):
                    if len(new_rows) >= 500:
                        raise ValidationError('Import a maximum of 500 questions at a time.')
                    answer = (row.get('answer') or '').strip().upper()
                    if answer not in 'ABCD' or len(answer) != 1:
                        raise ValidationError(f'Row {line}: answer must be A, B, C or D.')
                    try:
                        data = validate_question({'topic':row.get('topic'), 'difficulty':row.get('difficulty'), 'prompt':row.get('prompt'), 'options':[row.get(f'option_{c}') for c in 'abcd'], 'correct':'ABCD'.index(answer), 'explanation':row.get('explanation') or ''})
                    except ValidationError as problem:
                        raise ValidationError(f'Row {line}: {problem}')
                    normalized = data['prompt'].casefold()
                    data['topic'] = topic_names.setdefault(data['topic'].casefold(), data['topic'])
                    if normalized in existing or normalized in seen:
                        raise ValidationError(f'Row {line}: duplicate question. No rows have been imported.')
                    seen.add(normalized)
                    new_rows.append({**data, 'owner_id':g.user['id'], 'active':True})
                if not new_rows:
                    raise ValidationError('The file contains no questions.')
                g.repo.insert_many('questions', new_rows)
                flash(f'Imported {len(new_rows)} questions. All rows were validated before saving.', 'success')
                return redirect(url_for('bank'))
            except (ValidationError, StorageError, UnicodeError, csv.Error) as problem:
                error = 'Save the CSV as UTF-8, then try again.' if isinstance(problem, UnicodeError) else ('The CSV has an invalid row or quote. Use the formatter to check it.' if isinstance(problem, csv.Error) else str(problem))
        return render_template('import.html', error=error), 400 if error else 200

    @app.get('/bank/export.csv')
    @protected
    def export_csv():
        stream = io.StringIO(newline='')
        writer = csv.writer(stream)
        writer.writerow(['topic','difficulty','prompt','option_a','option_b','option_c','option_d','answer','explanation'])
        questions = rows('questions') if not request.args.get('template') else [{'topic':'Sample topic','difficulty':'easy','prompt':'What is 2 + 2?','options':['3','4','5','6'],'correct':1,'explanation':'Adding two and two gives four.'}]
        for q in questions:
            values = [q['topic'],q['difficulty'],q['prompt'],*q['options'],'ABCD'[q['correct']],q['explanation']]
            writer.writerow(["'"+str(v) if str(v).startswith(('=','+','-','@')) else v for v in values])
        return Response('\ufeff'+stream.getvalue(), mimetype='text/csv', headers={'Content-Disposition':'attachment; filename=folio-question-bank.csv'})

    def parse_spec(form):
        return validate_specification([{'topic':topic, **{d:form.get(f'{d}_{i}',0) for d in DIFFICULTIES}} for i, topic in enumerate(form.getlist('topic'))])

    @app.route('/blueprints', methods=['GET','POST'])
    @protected
    def blueprints():
        available = sorted({q['topic'] for q in rows('questions') if q['active']})
        error = None
        if request.method == 'POST':
            try:
                specification = parse_spec(request.form)
                title = clean_text(request.form.get('title'), 'Blueprint name', 100)
                description = clean_text(request.form.get('description',''), 'Description', 500, False)
                if any(r['topic'] not in available for r in specification):
                    raise ValidationError('Choose topics from your active question bank.')
                g.repo.insert('blueprints', {'owner_id':g.user['id'], 'title':title, 'description':description, 'specification':specification})
                flash('Specification saved. It is ready to use in a new test.', 'success')
                return redirect(url_for('blueprints'))
            except (ValidationError, StorageError) as problem:
                error = str(problem)
        return render_template('blueprints.html', blueprints=rows('blueprints'), topics=available, error=error), 400 if error else 200

    @app.route('/generate', methods=['GET','POST'])
    @protected
    def generate():
        questions, plans = rows('questions'), rows('blueprints')
        pools = Counter((q['topic'],q['difficulty']) for q in questions if q['active'])
        topics = sorted({q['topic'] for q in questions if q['active']})
        selected_id = request.values.get('blueprint', '')
        selected = next((p for p in plans if p['id']==selected_id), None)
        specification = selected['specification'] if selected else [{'topic':t, 'easy':2,'medium':1,'hard':1} for t in topics]
        error = None
        if request.method == 'POST':
            try:
                specification = parse_spec(request.form)
                title = clean_text(request.form.get('title'), 'Test title', 120)
                course = clean_text(request.form.get('course'), 'Course / section', 100)
                instructions = clean_text(request.form.get('instructions',''), 'Instructions', 1000, False)
                variants = integer(request.form.get('variants'), 'Number of sets', 1, 4)
                points = integer(request.form.get('points'), 'Points per question', 1, 10)
                duration = integer(request.form.get('duration'), 'Duration', 5, 240)
                sets = TestGenerator(questions).generate(specification, variants, request.form.get('shuffle')=='on', request.form.get('disjoint')=='on')
                exam = g.repo.insert('exams', {'owner_id':g.user['id'], 'title':title, 'course':course, 'instructions':instructions, 'duration':duration, 'points':points, 'specification':specification, 'sets':sets})
                flash(f'Created {variants} distinct test sets. Answer keys are ready.', 'success')
                return redirect(url_for('exam_detail', identity=exam['id']))
            except (ValidationError, StorageError) as problem:
                error = str(problem)
        return render_template('generate.html', plans=plans, selected_id=selected_id, specification=specification, topics=topics, pools=pools, error=error), 400 if error else 200

    @app.get('/exams')
    @protected
    def exams():
        return render_template('exams.html', exams=sorted(rows('exams'),key=lambda e:e['created_at'],reverse=True))

    @app.get('/exams/<identity>')
    @protected
    def exam_detail(identity):
        exam = record('exams', identity)
        label = request.args.get('set','A')
        selected = next((s for s in exam['sets'] if s['label']==label), None)
        if not selected:
            abort(404)
        return render_template('exam.html', exam=exam, selected=selected)

    @app.get('/exams/<identity>/print')
    @protected
    def print_exam(identity):
        exam = record('exams', identity)
        label = request.args.get('set','A')
        selected = next((s for s in exam['sets'] if s['label']==label), None)
        if not selected:
            abort(404)
        # Student export never includes hidden answers; answer key is a separate response.
        return render_template('print.html', exam=exam, selected=selected, answer_key=request.args.get('key')=='1')

    @app.get('/history')
    @protected
    def history():
        question_map = {q['id']:q for q in rows('questions')}
        usage = defaultdict(list)
        exams = sorted(rows('exams'),key=lambda e:e['created_at'],reverse=True)
        for exam in exams:
            for variant in exam['sets']:
                for item in variant['questions']:
                    usage[item['id']].append({'title':exam['title'], 'id':exam['id'], 'label':variant['label'], 'created_at':exam['created_at']})
                    question_map.setdefault(item['id'], item)
        return render_template('history.html', usage=usage, question_map=question_map, exams=exams)

    @app.get('/health')
    def health():
        return {'status':'ok','mode':app.config['DATA_MODE']}

    @app.errorhandler(StorageError)
    def storage_error(error):
        if request.path.startswith('/api/'):
            return {'error': str(error)}, error.status
        return render_template('error.html', title='We could not load your workspace', message=str(error)), 503
    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def http_error(error):
        if request.path.startswith('/api/'):
            return {'error': error.description}, error.code
        return render_template('error.html', title={400:'This request needs another look',403:'This belongs to another workspace',404:'That page is not here',413:'This file is a little too large'}.get(error.code,'Request failed'), message=error.description), error.code
    @app.errorhandler(500)
    def internal_error(error):
        if request.path.startswith('/api/'):
            return {'error': 'Something went wrong. Your saved work has not been changed.'}, 500
        return render_template('error.html', title='Something went wrong', message='Please try again. Your saved tests have not been changed.'), 500

    from .assessments import register_assessments
    register_assessments(app, protected, data_dir)
    if not app.testing and app.config.get('START_NOTIFICATION_WORKER', True):
        from .mail_worker import start_worker
        app.extensions['notification_stop'] = start_worker(app.extensions['assessment_store'])

    from .exports import register_exports
    register_exports(app, protected)

    from .api import register_api
    register_api(app, protected)

    @app.get('/pipeline')
    @protected
    def pipeline_page():
        return render_template('pipeline.html')

    @app.get('/architecture')
    def architecture_page():
        return app.send_static_file('architecture.html')

    @app.get('/compare')
    def compare_page():
        return app.send_static_file('compare.html')

    @app.get('/evidence/<path:name>')
    def evidence_file(name):
        return send_from_directory(root/'docs'/'evidence', name)
    return app
