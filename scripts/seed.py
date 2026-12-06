"""Seed non-destructively: python -m scripts.seed. Local study accounts only."""
import csv
import os
import uuid
from pathlib import Path
from werkzeug.security import generate_password_hash
from folio.repository import LocalRepository
from folio.seed import INSTRUCTOR, CHAIR, OTHER, DEFAULT_SPEC, seed_records
from folio.generator import TestGenerator

PASSWORD = 'StudyOnly!2026'


def seed(repository):
    profiles = []
    for role, existing in [('instructor', [INSTRUCTOR, OTHER]), ('chair', [CHAIR])]:
        for i in range(20):
            identity = existing[i] if i < len(existing) else str(uuid.uuid5(uuid.NAMESPACE_URL, f'folio/{role}/{i}'))
            email = f'{role}{i+1:02d}@example.test'
            profile = {'id': identity, 'owner_id': identity, 'name': f'Sample {role.title()} {i+1:02d}', 'email': email, 'role': role, 'password_hash': generate_password_hash(PASSWORD)}
            with repository.connect() as db:
                exists = db.execute("select 1 from documents where collection='profiles' and id=?", (identity,)).fetchone()
            if exists:
                # Preserve existing names and data; add hashed login credentials for panel tests.
                with repository.connect() as db:
                    import json
                    current = json.loads(db.execute("select payload from documents where collection='profiles' and id=?", (identity,)).fetchone()[0])
                profile = {**current, 'email': email, 'password_hash': profile['password_hash']}
                repository.update('profiles', identity, profile, {'id': identity})
            else:
                repository.insert('profiles', profile)
            profiles.append(profile)
    with repository.connect() as db:
        db.execute('create table if not exists local_accounts(email text primary key, profile_id text not null)')
        db.executemany('insert or ignore into local_accounts values (?,?)', [(p['email'], p['id']) for p in profiles])
    for index, user in enumerate(p for p in profiles if p['role'] == 'instructor'):
        questions = repository.list('questions', user)
        if len(questions) < 36:
            repository.insert_many('questions', [{k:v for k,v in q.items() if k != 'id'} for q in seed_records(user['id']) if not any(old['prompt'] == q['prompt'] for old in questions)])
        if not repository.list('blueprints', user):
            repository.insert('blueprints', {'owner_id': user['id'], 'title': 'Python essentials', 'description': 'Seeded review plan', 'specification': DEFAULT_SPEC})
        if not repository.list('exams', user):
            repository.insert('exams', {'owner_id': user['id'], 'title': 'Sample Python assessment', 'course': 'ELEC 4', 'instructions': 'Choose one answer.', 'duration': 30, 'points': 1, 'specification': DEFAULT_SPEC, 'sets': TestGenerator(repository.list('questions', user)).generate(DEFAULT_SPEC, 2)})
        if not repository.list('pipeline_runs', user):
            from pipeline.run import run_pipeline
            run_pipeline([{'topic': 'Pipeline practice', 'difficulty': 'easy', 'prompt': f'Which sample number identifies instructor {index+1}?', 'options': [str(index+1), 'none', 'unknown', 'not given'], 'correct': 0, 'explanation': 'A fictional seed item.'}], repository, user)
    with repository.connect() as db:
        return dict(db.execute('select collection,count(*) from documents group by collection'))


if __name__ == '__main__':
    from dotenv import load_dotenv
    load_dotenv()
    if os.getenv('DATA_MODE', 'demo') != 'demo':
        raise SystemExit('Use scripts/cloud_seed.py for Supabase; local seeding never uploads data.')
    counts = seed(LocalRepository(Path(os.getenv('DATA_DIR', 'data'))/'folio.sqlite'))
    print(counts)
    print('20 instructors + 20 chairs. Login: instructor01@example.test or chair01@example.test / ' + PASSWORD)
