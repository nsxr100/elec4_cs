"""JSON API, used by the Pipeline page and available to REST clients with session + CSRF."""
from flask import g, request, jsonify, abort
from .generator import ValidationError, validate_question, validate_specification, clean_text, integer, TestGenerator
from .repository import StorageError
from .trivia import fetch_questions
from pipeline.run import run_pipeline


def register_api(app, protected):
    def owned(table, identity):
        item = next((row for row in g.repo.list(table, g.user) if row['id'] == identity), None)
        if item is None:
            abort(404, 'Record not found.')
        if item['owner_id'] != g.user['id']:
            abort(403, 'Only the owner may change this record.')
        return item

    def body():
        data = request.get_json()
        if not isinstance(data, dict):
            raise ValidationError('Supply a JSON object.')
        return data

    @app.get('/api/session')
    def api_session():
        from flask import session
        return {'user': g.user, 'csrf': session['csrf']}

    @app.get('/api/questions')
    @protected
    def api_questions():
        return jsonify(g.repo.list('questions', g.user))

    @app.get('/api/questions/<identity>')
    @protected
    def api_question(identity):
        row = next((q for q in g.repo.list('questions', g.user) if q['id'] == identity), None)
        if row is None:
            abort(404, 'Question not found.')
        return jsonify(row)

    @app.post('/api/questions')
    @protected
    def api_question_add():
        data = validate_question(body())
        if any(q['prompt'].casefold() == data['prompt'].casefold() for q in g.repo.list('questions', g.user) if q['owner_id'] == g.user['id']):
            return {'error': 'A question with this prompt already exists.'}, 409
        return jsonify(g.repo.insert('questions', {**data, 'owner_id': g.user['id'], 'active': True})), 201

    @app.put('/api/questions/<identity>')
    @protected
    def api_question_update(identity):
        owned('questions', identity)
        data = validate_question(body())
        if any(q['id'] != identity and q['owner_id'] == g.user['id'] and q['prompt'].casefold() == data['prompt'].casefold() for q in g.repo.list('questions', g.user)):
            return {'error': 'A question with this prompt already exists.'}, 409
        return jsonify(g.repo.update('questions', identity, data, g.user))

    @app.delete('/api/questions/<identity>')
    @protected
    def api_question_archive(identity):
        owned('questions', identity)
        g.repo.update('questions', identity, {'active': False}, g.user)
        return '', 204

    @app.get('/api/blueprints')
    @protected
    def api_blueprints():
        return jsonify(g.repo.list('blueprints', g.user))

    @app.post('/api/blueprints')
    @protected
    def api_blueprint_add():
        data = body()
        return jsonify(g.repo.insert('blueprints', {'owner_id': g.user['id'], 'title': clean_text(data.get('title'), 'Title', 100), 'description': clean_text(data.get('description', ''), 'Description', 500, False), 'specification': validate_specification(data.get('specification'))})), 201

    @app.get('/api/exams')
    @protected
    def api_exams():
        return jsonify(g.repo.list('exams', g.user))

    @app.post('/api/exams')
    @protected
    def api_exam_add():
        data = body()
        specification = validate_specification(data.get('specification'))
        for flag in ('shuffle', 'disjoint'):
            if flag in data and not isinstance(data[flag], bool):
                raise ValidationError(flag + ' must be true or false.')
        exam = {'owner_id': g.user['id'], 'title': clean_text(data.get('title'), 'Title', 120), 'course': clean_text(data.get('course'), 'Course', 100), 'instructions': clean_text(data.get('instructions', ''), 'Instructions', 1000, False), 'duration': integer(data.get('duration', 30), 'Duration', 5, 240), 'points': integer(data.get('points', 1), 'Points', 1, 10), 'specification': specification}
        exam['sets'] = TestGenerator(g.repo.list('questions', g.user)).generate(specification, data.get('variants', 1), data.get('shuffle', True), data.get('disjoint', False))
        return jsonify(g.repo.insert('exams', exam)), 201

    @app.get('/api/pipeline/runs')
    @protected
    def api_pipeline_runs():
        return jsonify(sorted(g.repo.list('pipeline_runs', g.user), key=lambda r: r['started_at'], reverse=True)[:20])

    @app.post('/api/pipeline/import')
    @protected
    def api_pipeline_import():
        data = body()
        report = run_pipeline(data.get('rows'), g.repo, g.user)
        return jsonify(report), 201 if report['status'] == 'done' else 400

    @app.post('/api/trivia/preview')
    @protected
    def api_trivia_preview():
        return {'source': 'Open Trivia DB', 'license': 'CC BY-SA 4.0', 'questions': fetch_questions(body().get('amount', 5))}

    @app.errorhandler(ValidationError)
    def validation_error(error):
        return {'error': str(error)}, 400
