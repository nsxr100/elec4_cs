import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import pytest
from folio.app import create_app
from folio.seed import INSTRUCTOR, DEFAULT_SPEC
from folio.generator import TestGenerator as Generator
from folio.assessments import student_view
from folio.exports import prepare_csv


@pytest.fixture
def setup():
    with tempfile.TemporaryDirectory() as folder:
        app=create_app({'TESTING':True,'SECRET_KEY':'tests-only','DATA_MODE':'demo','DATA_DIR':folder})
        repo=app.extensions['repository']; teacher=repo.profile(INSTRUCTOR)
        exam=repo.insert('exams',{'owner_id':INSTRUCTOR,'title':'Python checkpoint','course':'CS 10','duration':5,'points':2,'instructions':'Choose one.','specification':DEFAULT_SPEC,'sets':Generator(repo.list('questions',teacher)).generate(DEFAULT_SPEC,1)})
        student=repo.register('Student One','student@example.test','StudyPass123','student')
        other=repo.register('Student Two','other@example.test','StudyPass123','student')
        clients=[]
        for user in (teacher,student,other):
            c=app.test_client();c.get('/login')
            with c.session_transaction() as s:token=s['csrf']
            if user==teacher:c.post('/login',data={'csrf':token,'role':'instructor'})
            else:c.post('/login',data={'csrf':token,'action':'login','email':user['email'],'password':'StudyPass123'})
            clients.append(c)
        yield app,exam,clients


def post(c,path,data=None,json=None):
    c.get('/health')
    with c.session_transaction() as s:token=s['csrf']
    if json is not None:return c.post(path,json=json,headers={'X-CSRF-Token':token})
    return c.post(path,data={'csrf':token,**(data or {})})


def assign(app,exam,teacher,kind='graded'):
    result=post(teacher,'/assessments',{'exam_id':exam['id'],'recipients':'student@example.test','kind':kind,'pass_mark':'75','due':datetime.fromtimestamp(time.time()+3600,timezone.utc).isoformat()})
    assert result.status_code==302
    with app.extensions['assessment_store'].transaction() as state:return next(iter(state['assignments']))


def start(app,exam,clients,kind='graded'):
    identity=assign(app,exam,clients[0],kind)
    response=post(clients[1],f'/assessments/{identity}/start')
    assert response.status_code==302
    return identity,response.location.rsplit('/',1)[-1]


def test_student_cannot_access_keys_or_manage_teacher_features(setup):
    app,exam,(teacher,student,other)=setup
    assert student.get('/').location.endswith('/assessments')
    for path in ['/bank','/generate','/api/questions','/api/exams',f"/exams/{exam['id']}",f"/exams/{exam['id']}/print?key=1",f"/exams/{exam['id']}/export.pdf?key=1",'/pipeline','/bank/format']:
        assert student.get(path).status_code==403,path
    assert post(student,'/assessments',{}).status_code==403


def test_targeting_resume_and_unreleased_answers(setup):
    app,exam,clients=setup
    a,t=start(app,exam,clients)
    teacher,student,other=clients
    assert post(other,f'/assessments/{a}/start').status_code==404
    assert other.get('/attempts/'+t).status_code==404
    assert teacher.get('/attempts/'+t).status_code==404
    with app.extensions['assessment_store'].transaction() as state:
        attempt=state['attempts'][t]; deadline=attempt['deadline']
        safe=student_view(attempt,state['assignments'][a])
        assert 'correct' not in safe and all('correct' not in q and 'explanation' not in q for q in safe['questions'])
    assert post(student,f'/assessments/{a}/start').location.endswith(t)
    with app.extensions['assessment_store'].transaction() as state:assert state['attempts'][t]['deadline']==deadline
    assert post(student,'/attempts/'+t,json={'answers':{'0':2}}).status_code==200
    assert post(student,'/attempts/'+t,json={'answers':{'0':True}}).status_code==400
    assert post(student,'/attempts/'+t,json={'answers':{},'submit':True}).json['submitted']
    with app.extensions['assessment_store'].transaction() as state:
        assert state['attempts'][t]['answers']=={'0':2}
        assert 'percent' not in student_view(state['attempts'][t],state['assignments'][a])
        assert len(state['outbox'])==1
    assert b'has not released' in student.get('/assessments').data


def test_release_finishes_active_attempt_once_and_queues_once(setup):
    app,exam,clients=setup;a,t=start(app,exam,clients)
    teacher,student,other=clients
    with app.extensions['assessment_store'].transaction() as state:
        correct=state['attempts'][t]['questions'][0]['correct']
    post(student,'/attempts/'+t,json={'answers':{'0':correct}})
    assert post(other,f'/assessments/{a}/release').status_code==404
    assert post(teacher,f'/assessments/{a}/release').status_code==302
    assert post(teacher,f'/assessments/{a}/release').status_code==302
    with app.extensions['assessment_store'].transaction() as state:
        attempt=state['attempts'][t]
        assert attempt['submitted'] and attempt['correct']==1
        assert student_view(attempt,state['assignments'][a])['feedback_visible']
        assert len(state['outbox'])==2
    assert post(student,'/attempts/'+t,json={'answers':{'0':(correct+1)%4}}).status_code==200
    with app.extensions['assessment_store'].transaction() as state:assert state['attempts'][t]['correct']==1
    assert b'Correct answer:' in student.get('/attempts/'+t).data


def test_timeout_rejects_late_answers_and_persists_saved(setup):
    app,exam,clients=setup;a,t=start(app,exam,clients)
    post(clients[1],'/attempts/'+t,json={'answers':{'0':1}})
    with app.extensions['assessment_store'].transaction() as state:state['attempts'][t]['deadline']=time.time()-1
    assert post(clients[1],'/attempts/'+t,json={'answers':{'0':2},'submit':True}).json['submitted']
    with app.extensions['assessment_store'].transaction() as state:assert state['attempts'][t]['answers']=={'0':1}


def test_practice_immediate_feedback_and_chat_safety(setup):
    app,exam,clients=setup;a,t=start(app,exam,clients,'practice')
    with patch('folio.integrations.ask_groq') as groq:
        assert post(clients[1],'/api/student/chat',json={'question':'help'}).status_code==409
        groq.assert_not_called()
    post(clients[1],'/attempts/'+t,json={'answers':{},'submit':True})
    with patch('folio.integrations.ask_groq',return_value='Study dictionaries.') as groq:
        result=post(clients[1],'/api/student/chat',json={'question':'How do I improve?'})
        assert result.json['answer']=='Study dictionaries.'
        feedback=groq.call_args.args[1]
        assert len(feedback)==1 and set(feedback[0])=={'title','percent','topics'}
        assert post(clients[1],'/api/student/chat',json={'question':'again'}).status_code==429
    assert b'Correct answer:' in clients[1].get('/attempts/'+t).data


def test_render_pages_and_pdf(setup):
    app,exam,clients=setup
    for c in clients:
        assert c.get('/assessments').status_code==200
        assert c.get('/trivia').status_code==200
    assert clients[0].get('/bank/format').status_code==200
    for path in [f"/exams/{exam['id']}/export.pdf",'/assessments/report.pdf']:
        response=clients[0].get(path)
        assert response.status_code==200 and response.data.startswith(b'%PDF')


def test_csv_formatter_normalizes_and_atomic_import(setup):
    app,exam,clients=setup
    text='Category,Level,Question,A,B,C,D,Correct Answer\nNew Topic,EASY,Which is correct?,One,Two,Three,Four,b\n'
    formatted,rows,issues=prepare_csv(text)
    assert not issues and rows[0]['answer']=='B' and rows[0]['difficulty']=='easy'
    invalid=text.replace(',b\n',',Z\n')
    response=post(clients[0],'/bank/format',{'csv':invalid,'action':'import'})
    assert b'Row 2:' in response.data
    assert post(clients[0],'/bank/format',{'csv':text,'action':'import'}).status_code==302
    assert post(clients[0],'/bank/format',{'csv':text,'action':'import'}).status_code==200 # duplicate rejected


def test_trivia_private_answers_and_first_choice_is_final(setup):
    app,exam,clients=setup
    questions=[{'prompt':f'Question {i}','options':['a','b','c','d'],'correct':0,'explanation':'source','topic':'Trivia','difficulty':'easy'} for i in range(5)]
    with patch('folio.trivia.fetch_questions',return_value=questions):
        round_=post(clients[1],'/api/trivia/play',json={}).json
    assert all('correct' not in q for q in round_['questions'])
    assert post(clients[2],'/api/trivia/answer',json={'id':round_['id'],'index':0,'choice':0}).status_code==404
    first=post(clients[1],'/api/trivia/answer',json={'id':round_['id'],'index':0,'choice':0}).json
    second=post(clients[1],'/api/trivia/answer',json={'id':round_['id'],'index':0,'choice':1}).json
    assert first==second

def test_mail_worker_disabled_and_uncertain_deliveries_do_not_repeat(setup):
    app,exam,clients=setup
    assign(app,exam,clients[0])
    from folio.mail_worker import deliver_pending
    store=app.extensions['assessment_store']
    with patch.dict('os.environ',{'NOTIFICATION_MAIL_MODE':'disabled'}),patch('folio.mail_worker.send_gmail') as send:
        assert deliver_pending(store)==0
        send.assert_not_called()
    from folio.repository import StorageError
    with patch.dict('os.environ',{'NOTIFICATION_MAIL_MODE':'gmail'}),patch('folio.mail_worker.send_gmail',side_effect=StorageError('uncertain')) as send:
        assert deliver_pending(store)==0
        assert deliver_pending(store)==0
        assert send.call_count==1
    with store.transaction() as state:assert next(iter(state['outbox'].values()))['status']=='uncertain'


def test_mail_worker_success_is_claimed_once(setup):
    app,exam,clients=setup
    assign(app,exam,clients[0])
    from folio.mail_worker import deliver_pending
    with patch.dict('os.environ',{'NOTIFICATION_MAIL_MODE':'gmail'}),patch('folio.mail_worker.send_gmail',return_value='message-id') as send:
        assert deliver_pending(app.extensions['assessment_store'])==1
        assert deliver_pending(app.extensions['assessment_store'])==0
        send.assert_called_once()


def test_private_postgres_store_uses_lock_and_rolls_back_errors():
    from folio.assessment_store import AssessmentStore
    from folio.repository import StorageError
    from unittest.mock import MagicMock
    import psycopg
    connection=MagicMock();connection.__enter__.return_value=connection
    connection.execute.return_value.fetchone.return_value=({},)
    store=AssessmentStore(url='postgresql://private-test-only')
    with patch('psycopg.connect',return_value=connection):
        with store.transaction() as state:state['value']=1
    calls=connection.execute.call_args_list
    assert 'FOR UPDATE' in calls[0].args[0]
    assert calls[1].args[1]==('{"value": 1}',)
    with patch('psycopg.connect',side_effect=psycopg.OperationalError('credential-must-not-leak')):
        with pytest.raises(StorageError) as caught:
            with store.transaction():pass
        assert 'credential-must-not-leak' not in str(caught.value)


def test_sqlite_rolls_back_failed_transition(setup):
    app,exam,clients=setup;store=app.extensions['assessment_store']
    with pytest.raises(RuntimeError):
        with store.transaction() as state:
            state['must_not_commit']=True
            raise RuntimeError('fail')
    with store.transaction() as state:assert 'must_not_commit' not in state
