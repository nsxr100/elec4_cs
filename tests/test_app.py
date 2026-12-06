import unittest
import tempfile
from pathlib import Path
import io
import csv
from folio.app import create_app
from folio.seed import INSTRUCTOR, CHAIR, OTHER, DEFAULT_SPEC

def csrf(client):
    client.get('/health')
    with client.session_transaction() as state:
        return state['csrf']

def post(client, path, data=None, **kw):
    return client.post(path, data={'csrf': csrf(client), **(data or {})}, **kw)

def exam_form():
    data = {'title': 'Python midterm', 'course': 'ELEC 4 / IV-BSIT C', 'instructions': 'Select the best answer.', 'variants': '2', 'points': '1', 'duration': '30', 'shuffle': 'on', 'topic': [r['topic'] for r in DEFAULT_SPEC]}
    for i, row in enumerate(DEFAULT_SPEC):
        for d in ('easy', 'medium', 'hard'):
            data[f'{d}_{i}'] = str(row[d])
    return data

class ApplicationTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp_path = Path(self.temp.name)
        self.app = create_app({'TESTING': True, 'SECRET_KEY': 'test-secret-only', 'DATA_DIR': self.temp.name, 'DATA_MODE': 'demo'})
        self.client = self.app.test_client()
        self.client.get('/login')
        with self.client.session_transaction() as state:
            token = state['csrf']
        self.client.post('/login', data={'csrf': token, 'role': 'instructor'})

    def test_login_redirect_csrf_and_logout(self):
        app = self.app
        client = self.client
        assert app.test_client().get('/bank').status_code == 302
        assert client.post('/logout').status_code == 400
        assert post(client, '/logout').status_code == 302
        assert client.get('/').status_code == 302

    def test_all_workspace_pages_render(self):
        client = self.client
        for path in ['/', '/bank', '/blueprints', '/generate', '/exams', '/history', '/bank/import', '/questions/new']:
            response = client.get(path)
            assert response.status_code == 200, (path, response.get_data(as_text=True))
        assert b'36' in client.get('/').data

    def test_filter_search_and_escape_html(self):
        app = self.app
        client = self.client
        response = client.get('/bank?q=Boolean&difficulty=easy')
        assert response.status_code == 200
        data = {'topic': 'Demo', 'difficulty': 'easy', 'prompt': '<script>alert(1)</script>', 'correct': '0', 'option_0': 'A', 'option_1': 'B', 'option_2': 'C', 'option_3': 'D', 'explanation': ''}
        assert post(client, '/questions/new', data).status_code == 302
        rendered = client.get('/bank?q=script').get_data(as_text=True)
        assert '&lt;script&gt;' in rendered
        assert '<script>alert(1)</script>' not in rendered

    def test_topic_capitalization_reuses_existing_topic(self):
        app = self.app
        client = self.client
        data = {'topic': 'python fundamentals', 'difficulty': 'easy', 'prompt': 'A unique test item?', 'correct': '0', 'option_0': 'A', 'option_1': 'B', 'option_2': 'C', 'option_3': 'D', 'explanation': ''}
        assert post(client, '/questions/new', data).status_code == 302
        repo = app.extensions['repository']
        saved = next((q for q in repo.list('questions', repo.profile(INSTRUCTOR)) if q['prompt'] == 'A unique test item?'))
        assert saved['topic'] == 'Python fundamentals'

    def test_question_edit_archive_restore_and_duplicate_rejection(self):
        app = self.app
        client = self.client
        repo = app.extensions['repository']
        q = repo.list('questions', repo.profile(INSTRUCTOR))[0]
        data = {'topic': q['topic'], 'difficulty': q['difficulty'], 'prompt': 'An edited question?', 'correct': '1', 'option_0': 'One', 'option_1': 'Two', 'option_2': 'Three', 'option_3': 'Four', 'explanation': 'Two is correct.'}
        assert post(client, f"/questions/{q['id']}/edit", data).status_code == 302
        assert post(client, '/questions/new', data).status_code == 400
        assert post(client, f"/questions/{q['id']}/archive").status_code == 302
        assert not repo.list('questions', repo.profile(INSTRUCTOR))[0]['active']
        post(client, f"/questions/{q['id']}/archive")
        assert repo.list('questions', repo.profile(INSTRUCTOR))[0]['active']

    def test_generation_persists_balanced_snapshot_and_usage(self):
        app = self.app
        client = self.client
        response = post(client, '/generate', exam_form())
        assert response.status_code == 302
        detail = client.get(response.location)
        assert detail.status_code == 200
        repo = app.extensions['repository']
        user = repo.profile(INSTRUCTOR)
        exams = repo.list('exams', user)
        assert len(exams) == 1 and len(exams[0]['sets']) == 2
        first = exams[0]['sets'][0]['questions'][0]
        repo.update('questions', first['id'], {'prompt': 'Later change'}, user)
        assert 'Later change' not in client.get(response.location).get_data(as_text=True)
        assert first['prompt'] in client.get('/history').get_data(as_text=True) or b'appearances' in client.get('/history').data
        assert client.get(response.location + '?set=Z').status_code == 404

    def test_failed_generation_creates_no_partial_record(self):
        app = self.app
        client = self.client
        data = exam_form()
        data.update(variants='4', disjoint='on')
        response = post(client, '/generate', data)
        assert response.status_code == 400
        assert b'need 8 active questions' in response.data
        repo = app.extensions['repository']
        assert repo.list('exams', repo.profile(INSTRUCTOR)) == []

    def test_print_student_copy_contains_no_hidden_answers(self):
        app = self.app
        client = self.client
        response = post(client, '/generate', exam_form())
        exam = app.extensions['repository'].list('exams', {'id': INSTRUCTOR, 'role': 'instructor'})[0]
        student = client.get(response.location + '/print').get_data(as_text=True)
        key = client.get(response.location + '/print?key=1').get_data(as_text=True)
        assert 'ANSWER KEY' not in student
        assert 'correct' not in student.lower()
        assert 'explanation' not in student.lower()
        for q in exam['sets'][0]['questions']:
            assert q['explanation'] not in student
        assert 'ANSWER KEY' in key
        assert b'Content-Security-Policy' not in client.get(response.location + '/print').data

    def test_instructor_isolation_and_chair_read_only_review(self):
        app = self.app
        client = self.client
        repo = app.extensions['repository']
        foreign = repo.insert('questions', {'owner_id': OTHER, 'topic': 'Other topic', 'difficulty': 'easy', 'prompt': 'A private question?', 'options': ['A', 'B', 'C', 'D'], 'correct': 0, 'explanation': 'Private explanation.', 'active': True})
        assert b'A private question?' not in client.get('/bank').data
        assert client.get(f"/questions/{foreign['id']}/edit").status_code == 404
        post(client, '/login', {'role': 'chair'})
        assert b'A private question?' in client.get('/bank').data
        assert client.get(f"/questions/{foreign['id']}/edit").status_code == 403
        assert post(client, f"/questions/{foreign['id']}/archive").status_code == 403

    def test_blueprint_validation_and_preselection(self):
        client = self.client
        valid = exam_form()
        valid['title'] = 'Balanced plan'
        valid['description'] = 'A sample specification.'
        response = post(client, '/blueprints', valid)
        assert response.status_code == 302
        assert b'Balanced plan' in client.get('/blueprints').data
        valid['topic'] = ['No such topic']
        valid['easy_0'] = '1'
        assert post(client, '/blueprints', valid).status_code == 400

    def test_csv_import_is_atomic_and_validates_duplicates(self):
        app = self.app
        client = self.client
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(['topic', 'difficulty', 'prompt', 'option_a', 'option_b', 'option_c', 'option_d', 'answer', 'explanation'])
        writer.writerow(['CSV topic', 'easy', 'CSV first?', 'One', 'Two', 'Three', 'Four', 'A', 'First.'])
        writer.writerow(['CSV topic', 'easy', 'CSV broken?', 'One', 'Two', 'Three', 'Four', 'Z', 'Bad key.'])
        content = stream.getvalue().encode()
        result = post(client, '/bank/import', {'file': (io.BytesIO(content), 'questions.csv')}, content_type='multipart/form-data')
        assert result.status_code == 400
        assert b'CSV first?' not in client.get('/bank').data
        valid = content.replace(b',Z,', b',B,')
        assert post(client, '/bank/import', {'file': (io.BytesIO(valid), 'questions.csv')}, content_type='multipart/form-data').status_code == 302
        assert b'CSV first?' in client.get('/bank').data
        assert post(client, '/bank/import', {'file': (io.BytesIO(valid), 'questions.csv')}, content_type='multipart/form-data').status_code == 400

    def test_csv_exports_include_template_and_escape_formulas(self):
        app = self.app
        client = self.client
        response = client.get('/bank/export.csv?template=1')
        assert response.status_code == 200 and 'attachment' in response.headers['Content-Disposition']
        repo = app.extensions['repository']
        repo.insert('questions', {'owner_id': INSTRUCTOR, 'topic': 'Spreadsheet', 'difficulty': 'easy', 'prompt': '=SUM(1,1)', 'options': ['a', 'b', 'c', 'd'], 'correct': 0, 'explanation': 'test', 'active': True})
        assert "'=SUM(1,1)" in client.get('/bank/export.csv').get_data(as_text=True)

    def test_unknown_routes_security_headers_and_bad_imports(self):
        client = self.client
        response = client.get('/not-here')
        assert response.status_code == 404
        assert response.headers['X-Frame-Options'] == 'DENY'
        assert response.headers['Cache-Control'] == 'no-store'
        assert post(client, '/bank/import', {'file': (io.BytesIO(b'\xff'), 'bad.csv')}, content_type='multipart/form-data').status_code == 400

    def test_local_storage_survives_restart(self):
        app = self.app
        client = self.client
        post(client, '/generate', exam_form())
        restarted = create_app({'TESTING': True, 'SECRET_KEY': 'test-secret-only', 'DATA_DIR': app.config['DATA_DIR'], 'DATA_MODE': 'demo'})
        repo = restarted.extensions['repository']
        assert len(repo.list('exams', repo.profile(INSTRUCTOR))) == 1

    def test_cloud_configuration_rejects_secret_keys(self):
        tmp_path = self.tmp_path
        with self.assertRaisesRegex(RuntimeError, 'secret/service-role'):
            create_app({'DATA_MODE': 'supabase', 'SUPABASE_URL': 'https://example.supabase.co', 'SUPABASE_PUBLISHABLE_KEY': 'sb_secret_never', 'SECRET_KEY': 'test-key', 'DATA_DIR': str(tmp_path)})
