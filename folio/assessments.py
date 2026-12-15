"""Assessment lifecycle and authorization. Answer keys stay in private storage."""
import copy
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from flask import g, request, render_template, redirect, url_for, abort, flash, jsonify, Response
from .assessment_store import AssessmentStore
from .generator import clean_text, integer, ValidationError


def email_list(text):
    import re
    items = list(dict.fromkeys(x.strip().lower() for x in text.replace(',', '\n').splitlines() if x.strip()))
    if not 1 <= len(items) <= 100 or any(not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', x) or len(x)>254 for x in items):
        raise ValidationError('Enter 1–100 valid student emails, one per line or separated by commas.')
    return items


def queue(state, identity, recipient, subject, body):
    state.setdefault('outbox', {}).setdefault(identity, {'id': identity, 'to': recipient, 'subject': subject, 'body': body, 'status': 'pending', 'created': time.time()})


def finish(state, attempt, assignment):
    if attempt.get('submitted'):
        return
    topics = defaultdict(lambda: {'correct': 0, 'total': 0})
    correct = 0
    for i, q in enumerate(attempt['questions']):
        hit = attempt['answers'].get(str(i)) == q['correct']
        correct += hit
        topics[q['topic']]['correct'] += hit
        topics[q['topic']]['total'] += 1
    attempt.update(submitted=time.time(), correct=correct, total=len(attempt['questions']), topics=dict(topics))
    attempt['percent'] = round(correct / attempt['total'] * 100, 2)
    if assignment['kind'] == 'practice' or assignment.get('released'):
        result_email(state, attempt, assignment)


def result_email(state, attempt, assignment):
    weak = [t for t,v in attempt['topics'].items() if v['correct']/v['total']*100 < assignment['pass_mark']]
    passed = attempt['percent'] >= assignment['pass_mark']
    queue(state, 'result:'+attempt['id'], attempt['email'], 'Folio | Assessment feedback ready',
          f"Your feedback for {assignment['title']} is ready. Score: {attempt['percent']}%. "
          + ('You reached the passing target. Keep building on your progress.' if passed else 'You can improve with focused practice. This result is a starting point, not a limit.')
          + (' Next step: review '+', '.join(weak)+', then try a practice assessment.' if weak else ' Next step: review your feedback and continue to the next assessment.')
          + '\nSign in to Folio to view the full report.')


def expire(state):
    clock = time.time()
    for attempt in state.get('attempts', {}).values():
        a = state['assignments'][attempt['assignment_id']]
        if not attempt.get('submitted') and (clock >= attempt['deadline'] or a.get('closed')):
            finish(state, attempt, a)


def student_view(attempt, assignment):
    visible = bool(attempt.get('submitted') and (assignment['kind']=='practice' or assignment.get('released')))
    result = {k: copy.deepcopy(v) for k,v in attempt.items() if k not in ('questions', 'correct', 'percent', 'topics')}
    result['questions'] = [{k: copy.deepcopy(v) for k,v in q.items() if visible or k not in ('correct','explanation')} for q in attempt['questions']]
    result['feedback_visible'] = visible
    if visible:
        result.update({k:copy.deepcopy(attempt[k]) for k in ('correct','percent','topics','total')})
    return result


def register_assessments(app, protected, data_dir):
    store = AssessmentStore(file=data_dir/'assessments.sqlite' if app.config['DATA_MODE']=='demo' else None,
                            url=app.config['SESSION_DATABASE_URL'] if app.config['DATA_MODE']=='supabase' else None)
    app.extensions['assessment_store'] = store

    def teacher():
        if g.user['role'] not in ('instructor','chair'):
            abort(403)

    def assignment_for(state, identity):
        a = state.get('assignments', {}).get(identity)
        if not a:
            abort(404)
        if g.user['role']=='student':
            if g.user['email'].lower() not in a['recipients']:
                abort(404)
        elif a['owner_id'] != g.user['id']:
            abort(404)
        return a

    @app.route('/assessments', methods=['GET','POST'])
    @protected
    def learning():
        if request.method=='POST':
            teacher()
            try:
                exam = next((e for e in g.repo.list('exams',g.user) if e['id']==request.form.get('exam_id') and e['owner_id']==g.user['id']),None)
                if not exam:
                    raise ValidationError('Choose one of your generated tests first.')
                recipients = email_list(request.form.get('recipients',''))
                try:
                    due = datetime.fromisoformat(request.form.get('due','').replace('Z','+00:00'))
                    if due.tzinfo is None:
                        raise ValueError()
                    deadline = due.timestamp()
                except ValueError:
                    raise ValidationError('Choose a valid availability deadline including its timezone.')
                if not time.time()+60 < deadline < time.time()+366*86400:
                    raise ValidationError('Choose a deadline more than a minute ahead and within one year.')
                kind = request.form.get('kind','graded')
                if kind not in ('graded','practice'):
                    raise ValidationError('Choose practice or graded.')
                a = {'id':str(uuid.uuid4()),'owner_id':g.user['id'],'title':exam['title'],'course':exam['course'],
                     'instructions':exam['instructions'],'duration':exam['duration'],'points':exam['points'],
                     'sets':copy.deepcopy(exam['sets']),'recipients':recipients,'due':deadline,'kind':kind,
                     'pass_mark':integer(request.form.get('pass_mark',75),'Passing percentage',1,100),'created':time.time(),'released':False,'closed':False}
                with store.transaction() as state:
                    state.setdefault('assignments',{})[a['id']]=a
                    for email in recipients:
                        queue(state,'assignment:'+a['id']+':'+email,email,'Folio | New assessment assigned',
                              f"A {kind} assessment is ready: {a['title']} ({a['course']}). Time allowed: {a['duration']} minutes. "
                              f"Due: {due.astimezone(timezone.utc).isoformat()}. Sign in to Folio and open Assessments. "
                              'Prepare a quiet space and take it one question at a time. You can do this.')
                flash('Assessment assigned. Notification emails are queued for the mail worker.','success')
                return redirect(url_for('learning'))
            except ValidationError as e:
                flash(str(e),'error')
        with store.transaction() as state:
            expire(state)
            if g.user['role']=='student':
                assignments=[{k:copy.deepcopy(v) for k,v in a.items() if k not in ('sets','recipients')} for a in state.get('assignments',{}).values() if g.user['email'].lower() in a['recipients']]
                attempts=[student_view(t,state['assignments'][t['assignment_id']]) for t in state.get('attempts',{}).values() if t['student_id']==g.user['id']]
            else:
                assignments=[{k:copy.deepcopy(v) for k,v in a.items() if k!='sets'} for a in state.get('assignments',{}).values() if a['owner_id']==g.user['id']]
                attempts=[copy.deepcopy(t) for t in state.get('attempts',{}).values() if state['assignments'][t['assignment_id']]['owner_id']==g.user['id']]
            notification_counts={}
            own_assignments={a['id'] for a in assignments}
            own_attempts={t['id'] for t in attempts}
            if g.user['role']!='student':
                for item in state.get('outbox',{}).values():
                    parts=item['id'].split(':')
                    if len(parts)>1 and (parts[0]=='assignment' and parts[1] in own_assignments or parts[0]=='result' and parts[1] in own_attempts):
                        notification_counts[item['status']]=notification_counts.get(item['status'],0)+1
        exams=g.repo.list('exams',g.user) if g.user['role']!='student' else []
        return render_template('assessments.html',assignments=sorted(assignments,key=lambda a:a['created'],reverse=True),attempts=attempts,exams=exams,clock=time.time(),notification_counts=notification_counts)

    @app.post('/assessments/<identity>/<action>')
    @protected
    def assessment_action(identity, action):
        with store.transaction() as state:
            expire(state)
            a=assignment_for(state,identity)
            if action=='start' and g.user['role']=='student':
                existing=next((t for t in state.get('attempts',{}).values() if t['assignment_id']==identity and t['student_id']==g.user['id']),None)
                if existing:
                    return redirect(url_for('attempt_page',identity=existing['id']))
                if a['closed'] or time.time()>=a['due']:
                    abort(400,'This assessment is closed.')
                import secrets
                selected=secrets.choice(a['sets'])
                t={'id':str(uuid.uuid4()),'assignment_id':identity,'student_id':g.user['id'],'email':g.user['email'].lower(),
                   'name':g.user['name'],'started':time.time(),'deadline':min(time.time()+a['duration']*60,a['due']),
                   'questions':copy.deepcopy(selected['questions']),'answers':{},'submitted':None,'label':selected['label']}
                state.setdefault('attempts',{})[t['id']]=t
                return redirect(url_for('attempt_page',identity=t['id']))
            if action=='release':
                teacher()
                # Closing is deliberate: no student can continue after keys become available.
                a['closed']=True
                a['released']=True
                for t in state.get('attempts',{}).values():
                    if t['assignment_id']==identity:
                        finish(state,t,a)
                        result_email(state,t,a)
                flash('Assessment closed. Saved answers were graded and feedback released.','success')
            else:
                abort(400,'Unknown assessment action.')
        return redirect(url_for('learning'))

    @app.route('/attempts/<identity>',methods=['GET','POST'])
    @protected
    def attempt_page(identity):
        with store.transaction() as state:
            expire(state)
            t=state.get('attempts',{}).get(identity)
            if not t or t['student_id']!=g.user['id'] or g.user['role']!='student':
                abort(404)
            a=assignment_for(state,t['assignment_id'])
            if request.method=='POST' and not t['submitted']:
                data=request.get_json(silent=True) if request.is_json else request.form
                answers=data.get('answers') if request.is_json else {str(i):data.get('q_'+str(i)) for i in range(len(t['questions']))}
                if not isinstance(answers,dict) or any(k not in {str(i) for i in range(len(t['questions']))} or isinstance(v,bool) or str(v) not in ('0','1','2','3') for k,v in answers.items() if v is not None):
                    abort(400,'Choose a valid option for each answer.')
                t['answers'].update({k:int(v) for k,v in answers.items() if v is not None})
                if data.get('submit'):
                    finish(state,t,a)
            safe=student_view(t,a)
            public_a={k:copy.deepcopy(v) for k,v in a.items() if k not in ('sets','recipients')}
        if request.is_json:
            return {'saved':True,'submitted':bool(safe['submitted']),'deadline':safe['deadline'],'server_time':time.time()}
        return render_template('attempt.html',attempt=safe,assessment=public_a,clock=time.time())

    @app.post('/api/student/chat')
    @protected
    def student_chat():
        if g.user['role']!='student':
            abort(403)
        from .integrations import ask_groq
        data=request.get_json(silent=True) or {}
        question=clean_text(data.get('question'),'Question',500)
        with store.transaction() as state:
            expire(state)
            active=any(t['student_id']==g.user['id'] and not t.get('submitted') for t in state.get('attempts',{}).values())
            if active:
                return {'error':'Finish your active assessment first. The study guide is unavailable during a timed attempt.'},409
            last=state.setdefault('chat_usage',{}).get(g.user['id'],{})
            day=datetime.now(timezone.utc).date().isoformat()
            if time.time()-last.get('time',0)<15 or (last.get('day')==day and last.get('count',0)>=30):
                return {'error':'Please wait 15 seconds between questions. The guide allows 30 requests per account each UTC day.'},429
            state['chat_usage'][g.user['id']]={'time':time.time(),'day':day,'count':last.get('count',0)+1 if last.get('day')==day else 1}
            feedback=[{'title':state['assignments'][t['assignment_id']]['title'],'percent':t['percent'],'topics':t['topics']} for t in state.get('attempts',{}).values() if t['student_id']==g.user['id'] and t.get('submitted') and (state['assignments'][t['assignment_id']]['kind']=='practice' or state['assignments'][t['assignment_id']].get('released'))][-8:]
        return {'answer':ask_groq(question,feedback)}

    @app.get('/assessments/report.pdf')
    @protected
    def learning_report_pdf():
        from .pdf_export import make_pdf
        lines=['Folio | Performance report',g.user['name']]
        with store.transaction() as state:
            expire(state)
            for t in state.get('attempts',{}).values():
                a=state['assignments'][t['assignment_id']]
                if (g.user['role']=='student' and t['student_id']==g.user['id'] and t.get('submitted') and (a['released'] or a['kind']=='practice')) or (g.user['role']!='student' and a['owner_id']==g.user['id'] and t.get('submitted')):
                    lines.extend([a['title']+' | '+t['name'],f"Score: {t['percent']}% | Target: {a['pass_mark']}%",*[f"{topic}: {v['correct']}/{v['total']}" for topic,v in t['topics'].items()]])
        return Response(make_pdf(lines),mimetype='application/pdf',headers={'Content-Disposition':'attachment; filename=folio-performance.pdf'})

    @app.get('/trivia')
    @protected
    def student_trivia_page():
        return render_template('trivia_play.html')

    @app.post('/api/trivia/play')
    @protected
    def trivia_play():
        from .trivia import fetch_questions
        questions=fetch_questions(5)
        import secrets
        for q in questions:
            order=list(range(4)); secrets.SystemRandom().shuffle(order)
            q['options']=[q['options'][i] for i in order]
            q['correct']=order.index(q['correct'])
        identity=str(uuid.uuid4())
        with store.transaction() as state:
            rounds=state.setdefault('trivia',{})
            for key in list(rounds):
                if rounds[key]['expires']<time.time() or rounds[key]['user_id']==g.user['id']:
                    del rounds[key]
            rounds[identity]={'user_id':g.user['id'],'questions':questions,'answers':{},'expires':time.time()+1800}
        return {'id':identity,'questions':[{k:v for k,v in q.items() if k not in ('correct','explanation')} for q in questions]}

    @app.post('/api/trivia/answer')
    @protected
    def trivia_answer():
        data=request.get_json(silent=True) or {}
        index=integer(data.get('index'),'Question',0,4)
        choice=integer(data.get('choice'),'Choice',0,3)
        with store.transaction() as state:
            round_=state.get('trivia',{}).get(data.get('id'))
            if not round_ or round_['user_id']!=g.user['id'] or round_['expires']<time.time():
                abort(404,'Start a fresh trivia round.')
            round_['answers'].setdefault(str(index),choice)
            q=round_['questions'][index]
            return {'correct':q['correct'],'right':round_['answers'][str(index)]==q['correct'],
                    'score':sum(v==round_['questions'][int(k)]['correct'] for k,v in round_['answers'].items()),'answered':len(round_['answers'])}
