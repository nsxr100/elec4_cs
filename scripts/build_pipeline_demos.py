"""Build eight CSV demonstrations and verify them in an isolated local database."""
import csv
import io
import json
import tempfile
from pathlib import Path
from folio.repository import LocalRepository
from folio.seed import INSTRUCTOR
from pipeline.run import run_pipeline

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'data' / 'pipeline-demo'
FIELDS = ['topic', 'difficulty', 'prompt', 'option_a', 'option_b', 'option_c', 'option_d', 'answer', 'explanation']


def question(topic, prompt, correct, alternatives, explanation, index, difficulty='easy'):
    options = list(map(str, [correct] + alternatives))
    rotation = index % 4
    options = options[rotation:] + options[:rotation]
    return dict(zip(FIELDS, [topic, difficulty, prompt] + options +
                    ['ABCD'[options.index(str(correct))], explanation]))


def main():
    OUTPUT.mkdir(exist_ok=True)
    arithmetic, strings, remainder, cleanup, duplicate = [], [], [], [], []
    for i in range(20):
        n = i + 11
        arithmetic.append(question('Demo arithmetic', f'For n = {n}, what does (n + 2) * 3 return?',
            (n+2)*3, [n+6, n*3+2, (n+2)*2], 'Parentheses are evaluated before multiplication.', i))
        word = 'book' + str(n)
        strings.append(question('Demo strings', f'What does "{word}"[1:4] return?',
            word[1:4], [word[:3], word[1:5], word[-3:]],
            'The slice includes positions 1, 2, and 3; position 4 is excluded.', i))
        remainder.append(question('Demo operators', f'What is the remainder of {n} % 7 in Python?',
            n%7, [(n%7+1)%7, (n%7+2)%7, (n%7+3)%7],
            'The modulo operator returns the remainder after division by seven.', i))
        value = f'item{n}'
        row = question('Demo cleanup' if i==0 else 'demo cleanup',
            f'What does "  {value}  ".strip() return?', value,
            [f'_{value}_', value.upper(), value+'!'],
            'strip() removes leading and trailing whitespace.', i)
        # Formatting the CSV fields tests trimming without changing literal code inside the prompt.
        row['topic'] = '  '+row['topic']+'  '
        row['prompt'] = '  '+row['prompt']+'  '
        row['explanation'] = '  '+row['explanation']+'  '
        row['answer'] = ' '+row['answer'].lower()+' '
        for key in ('option_a','option_b','option_c','option_d'):
            row[key] = '  '+row[key]+'  '
        cleanup.append(row)
        if i < 15:
            duplicate.append(question('Demo duplicate removal', f'What does len(list(range({n}))) return?',
                n, [n-1,n+1,n+2], 'range(n) supplies n integers when n is positive.', i))
    duplicate += [dict(row, prompt=' '+row['prompt'].upper()+' ') for row in duplicate[:5]]
    missing = [dict(row, topic='Demo required fields', prompt=row['prompt'].replace('(n + 2) * 3','(n + 2) * 3')) for row in arithmetic]
    missing[7]['prompt'] = ''
    invalid = [dict(row, topic='Demo difficulty validation') for row in remainder]
    invalid[11]['difficulty'] = 'expert'
    cases = [
        ('01_valid_arithmetic.csv', arithmetic, FIELDS, 'done', 20, None),
        ('02_valid_string_slices.csv', strings, FIELDS, 'done', 20, None),
        ('03_valid_modulo.csv', remainder, FIELDS, 'done', 20, None),
        ('04_clean_whitespace_and_case.csv', cleanup, FIELDS, 'done', 20, None),
        ('05_remove_duplicate_prompts.csv', duplicate, FIELDS, 'done', 15, None),
        ('06_reject_missing_prompt.csv', missing, FIELDS, 'failed', 0, 'Validate'),
        ('07_reject_invalid_difficulty.csv', invalid, FIELDS, 'failed', 0, 'Validate'),
        ('08_reject_missing_answer_column.csv', strings, [f for f in FIELDS if f!='answer'], 'failed', 0, 'Acquire'),
    ]
    results = []
    with tempfile.TemporaryDirectory() as directory:
        repo = LocalRepository(Path(directory)/'demo.sqlite')
        user = repo.profile(INSTRUCTOR)
        for name, rows, fields, status, imported, failed_stage in cases:
            text = io.StringIO(newline='')
            writer = csv.DictWriter(text, fieldnames=fields, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(rows)
            content = text.getvalue()
            (OUTPUT/name).write_text(content, encoding='utf-8', newline='')
            before = len(repo.list('questions',user))
            report = run_pipeline(content, repo, user)
            after = len(repo.list('questions',user))
            assert report['status']==status, (name, report)
            assert after-before==imported, (name, after-before)
            if failed_stage:
                assert report['stages'][-1]['name']==failed_stage
            if name.startswith('04'):
                stored = [q for q in repo.list('questions',user) if q['topic'].lower()=='demo cleanup']
                assert len(stored)==20 and {q['topic'] for q in stored}=={'Demo cleanup'}
                assert all(q['prompt']==q['prompt'].strip() for q in stored)
            if name.startswith('05'):
                assert len(report['rejected'])==5
            results.append({'file':name,'input_rows':len(rows),'status':status,
                            'imported':imported,'failed_stage':failed_stage,
                            'rejections':len(report['rejected'])})
        # Repeating an already imported file must not add records.
        before = len(repo.list('questions',user))
        repeat = run_pipeline((OUTPUT/'01_valid_arithmetic.csv').read_text(), repo, user)
        assert repeat['status']=='failed' and len(repo.list('questions',user))==before
    (OUTPUT/'verification.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
    print('Created and verified 8 CSV files (20 input rows each). No live or project database was modified.')
    for result in results:
        print(f"{result['file']}: {result['status']}, {result['imported']} imported")


if __name__=='__main__':
    main()
