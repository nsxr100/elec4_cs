"""CSV preparation is separate from saving: preview, fix and download first."""
import csv
import io
import re
from flask import request, g, render_template, Response, flash, redirect, url_for, abort
from .generator import validate_question, ValidationError
from .repository import StorageError

COLUMNS=['topic','difficulty','prompt','option_a','option_b','option_c','option_d','answer','explanation']
ALIASES={'question':'prompt','question_text':'prompt','correct_answer':'answer','correct_option':'answer','category':'topic','level':'difficulty','a':'option_a','b':'option_b','c':'option_c','d':'option_d'}


def prepare_csv(text, existing=()):
    if len(text.encode('utf-8'))>400000:
        raise ValidationError('Use a CSV smaller than 400 KB.')
    reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff')),strict=True)
    if not reader.fieldnames:
        raise ValidationError('Add a header row. Download the question template for an example.')
    headers=[ALIASES.get(re.sub(r'\s+','_',h.strip().lower()),re.sub(r'\s+','_',h.strip().lower())) for h in reader.fieldnames]
    if len(headers)!=len(set(headers)):
        raise ValidationError('Two columns map to the same header. Rename the duplicate column.')
    missing=set(COLUMNS[:-1])-set(headers)
    if missing:
        raise ValidationError('Missing columns: '+', '.join(sorted(missing))+'. Rename your columns to match the template.')
    reader.fieldnames=headers
    rows=[]; errors=[]; seen={q['prompt'].strip().casefold() for q in existing}
    for line,row in enumerate(reader,2):
        if len(rows)>=500:
            raise ValidationError('Use a maximum of 500 rows.')
        if None in row or any(row.get(c) is None for c in COLUMNS[:-1]):
            errors.append(f'Row {line}: the number of values does not match the header. Check commas and quotes.')
        clean={c:(row.get(c) or '').strip() for c in COLUMNS}
        clean['difficulty']=clean['difficulty'].lower();clean['answer']=clean['answer'].upper()
        rows.append(clean)
        try:
            if clean['answer'] not in tuple('ABCD'):
                raise ValidationError('Answer must be A, B, C or D.')
            validate_question({**clean,'options':[clean['option_'+c] for c in 'abcd'],'correct':'ABCD'.index(clean['answer'])})
            key=clean['prompt'].casefold()
            if key in seen:
                raise ValidationError('Duplicate question. Remove it or change the prompt before importing.')
            seen.add(key)
        except ValidationError as e:
            errors.append(f'Row {line}: {e}')
    if not rows:
        raise ValidationError('The CSV contains no question rows.')
    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=COLUMNS);writer.writeheader();writer.writerows(rows)
    return stream.getvalue(),rows,errors


def register_exports(app,protected):
    @app.route('/bank/format',methods=['GET','POST'])
    @protected
    def csv_formatter():
        text=''; rows=[]; errors=[]
        if request.method=='POST':
            try:
                upload=request.files.get('file')
                text=upload.read().decode('utf-8-sig') if upload and upload.filename else request.form.get('csv','')
                text,rows,errors=prepare_csv(text,g.repo.list('questions',g.user))
                action=request.form.get('action')
                if action=='download':
                    if errors:
                        flash('Download includes rows still needing fixes. It has not been imported.','error')
                    stream=io.StringIO(newline='');writer=csv.DictWriter(stream,fieldnames=COLUMNS);writer.writeheader()
                    for row in rows:
                        writer.writerow({k:"'"+v if v.startswith(('=','+','-','@')) else v for k,v in row.items()})
                    return Response('\ufeff'+stream.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=folio-formatted-questions.csv'})
                if action=='import' and not errors:
                    records=[{**validate_question({**r,'options':[r['option_'+c] for c in 'abcd'],'correct':'ABCD'.index(r['answer'])}),'owner_id':g.user['id'],'active':True} for r in rows]
                    g.repo.insert_many('questions',records)
                    flash(f'Imported {len(records)} validated questions.','success')
                    return redirect(url_for('bank'))
            except (ValidationError,UnicodeError,csv.Error,StorageError) as e:
                errors=[str(e) if not isinstance(e,UnicodeError) else 'Save the CSV using UTF-8 encoding, then try again.']
        return render_template('formatter.html',csv_text=text,rows=rows,issues=errors,columns=COLUMNS)

    @app.get('/exams/<identity>/export.pdf')
    @protected
    def exam_pdf(identity):
        from .pdf_export import make_pdf
        exam=next((e for e in g.repo.list('exams',g.user) if e['id']==identity),None)
        if not exam:
            abort(404)
        variant=next((s for s in exam['sets'] if s['label']==request.args.get('set','A')),None)
        if not variant:
            abort(404)
        key=request.args.get('key')=='1'
        lines=['Folio | '+exam['title'],exam['course']+' | Set '+variant['label'],f"{exam['duration']} minutes | {exam['points']} point(s) per question",'INSTRUCTOR ANSWER KEY' if key else 'Name: ____________________  Date: _______________',exam['instructions'],'']
        for i,q in enumerate(variant['questions'],1):
            lines.extend([f"{i}. {q['prompt']}",*[f"   {'ABCD'[j]}. {option}" for j,option in enumerate(q['options'])]])
            if key:
                lines.extend(['Answer: '+'ABCD'[q['correct']],q['explanation']])
            lines.append('')
        return Response(make_pdf(lines),mimetype='application/pdf',headers={'Content-Disposition':'attachment; filename=folio-'+('answer-key' if key else 'student-copy')+'.pdf'})
