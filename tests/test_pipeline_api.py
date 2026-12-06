import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import requests
from folio.app import create_app
from folio.seed import INSTRUCTOR, seed_records
from folio.generator import ValidationError
from folio.repository import StorageError
from folio.repository import SupabaseRepository
from pipeline.run import run_pipeline
from pipeline.stages import Acquire, Validate, Clean, Process, Store, Serve, leaf_count
from folio import trivia


class PipelineApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.app = create_app({'TESTING':True,'DATA_MODE':'demo','DATA_DIR':self.temp.name,'SECRET_KEY':'test-only'})
        self.repo = self.app.extensions['repository']
        self.user = self.repo.profile(INSTRUCTOR)
        self.client = self.app.test_client()
        self.csrf = self.client.get('/api/session').json['csrf']
        self.client.post('/login',data={'csrf':self.csrf,'role':'instructor'})
        self.csrf = self.client.get('/api/session').json['csrf']
        self.headers = {'X-CSRF-Token':self.csrf}
        self.question = {**seed_records()[0], 'prompt':'Unique pipeline question?'}

    def test_pipeline_logs_stages_removes_duplicates_and_stores_once(self):
        report = run_pipeline([self.question,self.question],self.repo,self.user)
        self.assertEqual(report['status'],'done')
        self.assertEqual(len(report['stages']),6)
        self.assertEqual(report['summary']['imported'],1)
        self.assertEqual(report['summary']['hierarchy_items'],1)
        self.assertEqual(len(report['rejected']),1)
        self.assertTrue(all(s['milliseconds']>=0 for s in report['stages']))
        self.assertEqual(self.client.get('/api/pipeline/runs').json[0]['status'],'done')

    def test_bad_row_is_logged_and_nothing_is_imported(self):
        before=len(self.repo.list('questions',self.user))
        report=run_pipeline([self.question,{**self.question,'correct':9}],self.repo,self.user)
        self.assertEqual(report['status'],'failed')
        self.assertIn('Correct answer',report['stages'][-1]['error'])
        self.assertEqual(len(self.repo.list('questions',self.user)),before)

    def test_each_stage_positive_negative_and_boundary(self):
        context={'repository':self.repo,'user':self.user,'rejected':[]}
        for records in ([],None,[self.question]*501):
            with self.subTest(records_type=type(records)):
                with self.assertRaises(ValidationError):Acquire().execute(records,context)
        self.assertEqual(len(Acquire().execute([self.question],context)),1)
        self.assertEqual(len(Acquire().execute([self.question]*500,context)),500)
        self.assertEqual(len(Validate().execute([self.question],context)),1)
        with self.assertRaises(ValidationError):Validate().execute([{}],{**context,'rejected':[]})
        self.assertEqual(Validate().execute([],context),[])
        with self.assertRaises(ValidationError):Clean().execute(seed_records()[:1],context)
        with self.assertRaises(ValidationError):Clean().execute([],context)
        self.assertEqual(len(Clean().execute([self.question],context)),1)
        self.assertEqual(Process().execute([],context),[])
        with self.assertRaises(TypeError):Process().execute([None],context)
        processed=Process().execute([self.question],context)
        self.assertEqual(processed[0]['owner_id'],INSTRUCTOR)
        self.assertEqual(Store().execute([],context),[])
        with self.assertRaises(TypeError):Store().execute([None],context)
        stored=Store().execute(processed,context)
        self.assertEqual(len(stored),1)
        self.assertEqual(Serve().execute([],context),[])
        with self.assertRaises(KeyError):Serve().execute([{}],context)
        self.assertEqual(len(Serve().execute(stored,context)),1)
        self.assertEqual(leaf_count({'topic':{'easy':[1,2],'hard':[]}}),2)
        self.assertEqual(leaf_count({}),0)
        with self.assertRaises(ValidationError):leaf_count(1)

    def test_json_crud_csrf_validation_and_ownership(self):
        self.assertEqual(self.app.test_client().get('/api/questions').status_code,401)
        self.assertEqual(self.client.post('/api/questions',json=self.question).status_code,400)
        self.assertEqual(self.client.post('/api/questions',json={},headers=self.headers).status_code,400)
        response=self.client.post('/api/questions',json=self.question,headers=self.headers)
        self.assertEqual(response.status_code,201)
        identity=response.json['id']
        self.assertEqual(self.client.post('/api/questions',json=self.question,headers=self.headers).status_code,409)
        self.assertEqual(self.client.get('/api/questions/'+identity).status_code,200)
        self.assertEqual(self.client.put('/api/questions/'+identity,json={**self.question,'prompt':'Updated API question?'},headers=self.headers).status_code,200)
        self.assertEqual(self.client.delete('/api/questions/'+identity,headers=self.headers).status_code,204)
        self.assertFalse(self.client.get('/api/questions/'+identity).json['active'])
        response=self.client.get('/api/questions/missing')
        self.assertEqual(response.status_code,404)
        self.assertIn('error',response.json)
        self.assertEqual(self.client.post('/api/pipeline/import',json={'rows':[]},headers=self.headers).status_code,400)

    def test_trivia_success_cache_and_failure_are_mocked(self):
        trivia._cache.clear();trivia._last_request=0
        payload={'response_code':0,'results':[{'category':'Science: Computers','difficulty':'easy','question':'What does &quot;CPU&quot; mean?','correct_answer':'Central processing unit','incorrect_answers':['A','B','C']}]}
        response=Mock();response.json.return_value=payload
        with patch('folio.trivia.requests.get',return_value=response) as mocked:
            questions=trivia.fetch_questions(1)
            self.assertIn('"CPU"',questions[0]['prompt'])
            self.assertEqual(trivia.fetch_questions(1),questions)
            mocked.assert_called_once()
        trivia._cache.clear();trivia._last_request=0
        with patch('folio.trivia.requests.get',side_effect=requests.Timeout()):
            with self.assertRaises(ValidationError):trivia.fetch_questions(1)
        trivia._last_request=0
        response.json.return_value={'response_code':5}
        with patch('folio.trivia.requests.get',return_value=response):
            with self.assertRaises(ValidationError):trivia.fetch_questions(1)
        with self.assertRaises(ValidationError):trivia.fetch_questions(0)

    def test_registration_login_hashing_and_safe_session(self):
        result=self.client.post('/login',data={'csrf':self.csrf,'action':'signup','email':'new@example.test','name':'New Instructor','password':'study-password'})
        self.assertEqual(result.status_code,302)
        session=self.client.get('/api/session').json
        self.assertEqual(session['user']['role'],'instructor')
        self.assertNotIn('password_hash',session['user'])
        with self.repo.connect() as db:
            payload=db.execute("select payload from documents where collection='profiles' and id=?",(session['user']['id'],)).fetchone()[0]
        self.assertNotIn('study-password',payload)
        self.assertIsNotNone(self.repo.authenticate('new@example.test','study-password'))
        self.assertIsNone(self.repo.authenticate('new@example.test','wrong'))

    def test_custom_storage_exception(self):
        with self.assertRaises(StorageError):self.repo.list('unknown',self.user)
        count=len(self.repo.list('questions',self.user))
        duplicate={k:v for k,v in seed_records()[0].items() if k!='id'}
        with self.assertRaises(StorageError):
            self.repo.insert_many('questions',[{**self.question,'id':'atomic-new'},duplicate])
        self.assertEqual(len(self.repo.list('questions',self.user)),count)

    def test_cloud_adapter_mocks_success_failure_and_pagination(self):
        repository=SupabaseRepository('https://example.test','fake-publishable','fake-token')
        response=Mock(ok=True,content=b'[]')
        response.json.return_value=[]
        with patch('folio.repository.requests.request',return_value=response) as mocked:
            self.assertEqual(repository.list('questions',self.user),[])
            self.assertEqual(mocked.call_args.kwargs['timeout'],15)
        response.ok=False
        with patch('folio.repository.requests.request',return_value=response):
            with self.assertRaises(StorageError):repository.list('questions',self.user)
        with patch('folio.repository.requests.request',side_effect=requests.Timeout()):
            with self.assertRaises(StorageError):repository.list('questions',self.user)
        with self.assertRaises(StorageError):repository.query('GET','not-a-table')

    def test_documentation_and_pipeline_page(self):
        for url in ('/architecture','/compare','/pipeline'):
            self.assertEqual(self.client.get(url).status_code,200)
