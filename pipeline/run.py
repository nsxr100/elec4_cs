"""Run with python -m pipeline.run [path.csv]; also used by the web import workflow."""
import argparse
import logging
from folio.generator import ValidationError
from folio.repository import StorageError
import json
from pathlib import Path
from time import perf_counter
from datetime import datetime, timezone
from .stages import Acquire, Validate, Clean, Process, Store, Serve, leaf_count


def run_pipeline(records, repository, user):
    context = {'repository': repository, 'user': user, 'rejected': []}
    report = {'owner_id': user['id'], 'started_at': datetime.now(timezone.utc).isoformat(), 'status': 'running', 'stages': [], 'rejected': context['rejected']}
    stages = [Acquire(), Validate(), Clean(), Process(), Store(), Serve()]
    error = None
    for stage in stages:
        entry = {'name': stage.name, 'records_in': len(records) if isinstance(records, list) else 0, 'records_out': 0, 'status': 'done'}
        started = perf_counter()
        try:
            records = stage.execute(records, context)
        except Exception as problem:
            if isinstance(problem,(ValidationError,StorageError)):
                message=str(problem)
            else:
                logging.getLogger(__name__).exception('Pipeline stage failed')
                message='This import could not be completed. Please check the file and try again, or contact your instructor.'
            entry.update(status='failed', error=message)
            error = problem
        else:
            entry['records_out'] = len(records)
        finally:
            entry['milliseconds'] = round((perf_counter() - started) * 1000, 3)
            entry['execution_count'] = stage.run_count
            report['stages'].append(entry)
        if error:
            break
    report['status'] = 'failed' if error else 'done'
    report['summary'] = context.get('summary', {})
    if not error:
        hierarchy = {}
        for row in records:
            hierarchy.setdefault(row['topic'], {}).setdefault(row['difficulty'], []).append(row['id'])
        report['summary']['hierarchy_items'] = leaf_count(hierarchy)
    repository.insert('pipeline_runs', report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', nargs='?', default='data/raw/questions.csv')
    options = parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv()
    from folio.app import create_app
    from folio.seed import INSTRUCTOR
    app = create_app()
    if app.config['DATA_MODE'] != 'demo':
        parser.error('CLI imports use the local study database; use the authenticated web pipeline for Supabase.')
    repository = app.extensions['repository']
    report = run_pipeline(Path(options.csv).read_text(encoding='utf-8-sig'), repository, repository.profile(INSTRUCTOR))
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report['status'] == 'done' else 1)


if __name__ == '__main__':
    main()
