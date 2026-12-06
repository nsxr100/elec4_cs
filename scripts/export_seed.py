"""Create optional Supabase sample-bank SQL from the Python teaching questions."""
import sys
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from folio.seed import seed_records, DEFAULT_SPEC

def quote(value):
    return "'" + str(value).replace("'", "''") + "'"

rows = []
for question in seed_records():
    rows.append('(' + ','.join(['owner',quote(question['topic']),quote(question['difficulty']),quote(question['prompt']),quote(json.dumps(question['options']))+'::jsonb',str(question['correct']),quote(question['explanation']),'true']) + ')')
sql = '''-- Optional fictional Python teaching bank. Replace the account email below.
-- Run AFTER schema.sql and after the instructor has registered through the app.
do $$
declare owner uuid;
begin
  select id into owner from public.folio_profiles where email=lower('REPLACE_WITH_INSTRUCTOR_EMAIL');
  if owner is null then raise exception 'Register the instructor and replace the email first.'; end if;
  insert into public.folio_questions(owner_id,topic,difficulty,prompt,options,correct,explanation,active) values
'''+',\n'.join(rows)+''' on conflict do nothing;
  if not exists(select 1 from public.folio_blueprints where owner_id=owner and title='Python essentials') then
    insert into public.folio_blueprints(owner_id,title,description,specification) values(owner,'Python essentials','A balanced 12-item check of the core concepts.',
'''+quote(json.dumps(DEFAULT_SPEC))+'''::jsonb);
  end if;
end; $$;
'''
(ROOT/'supabase/seed.sql').write_text(sql, encoding='utf-8')
print('Prepared optional 36-question bank and blueprint seed.')
