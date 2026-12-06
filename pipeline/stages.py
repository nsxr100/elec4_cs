"""Each stage owns one operation; the runner records timing and row counts."""
import csv
import io
from abc import ABC, abstractmethod
from folio.generator import validate_question, ValidationError


class PipelineStage(ABC):
    def __init__(self, name):
        self._name = name
        self.__runs = 0

    @property
    def name(self):
        return self._name

    @property
    def run_count(self):
        return self.__runs

    def execute(self, records, context):
        self.__runs += 1
        return self.run(records, context)

    @abstractmethod
    def run(self, records, context):
        raise NotImplementedError


class Acquire(PipelineStage):
    def __init__(self):
        super().__init__('Acquire')

    def run(self, records, context):
        if isinstance(records, str):
            reader = csv.DictReader(io.StringIO(records))
            if not reader.fieldnames or not {'topic', 'prompt', 'difficulty', 'answer', 'option_a', 'option_b', 'option_c', 'option_d'}.issubset(reader.fieldnames):
                raise ValidationError('CSV is missing question columns.')
            records = list(reader)
        if not isinstance(records, list) or not 1 <= len(records) <= 500:
            raise ValidationError('Supply between 1 and 500 question rows.')
        return records


class Validate(PipelineStage):
    def __init__(self):
        super().__init__('Validate')

    def run(self, records, context):
        valid = []
        for index, row in enumerate(records, 2):
            try:
                if not isinstance(row, dict):
                    raise ValidationError('A row must be an object.')
                if 'options' not in row:
                    answer = (row.get('answer') or '').strip().upper()
                    if answer not in tuple('ABCD'):
                        raise ValidationError('Answer must be A, B, C or D.')
                    row = {**row, 'options': [row.get('option_' + c) for c in 'abcd'], 'correct': 'ABCD'.index(answer)}
                valid.append(validate_question(row))
            except ValidationError as error:
                context['rejected'].append({'row': index, 'reason': str(error)})
        if context['rejected']:
            raise ValidationError('Import cancelled: ' + '; '.join(f"row {r['row']}: {r['reason']}" for r in context['rejected']))
        return valid


class Clean(PipelineStage):
    def __init__(self):
        super().__init__('Clean')

    def run(self, records, context):
        existing = context['repository'].list('questions', context['user'])
        seen = {q['prompt'].strip().casefold() for q in existing}
        topics = {q['topic'].casefold(): q['topic'] for q in existing}
        output = []
        for row in records:
            key = row['prompt'].casefold()
            if key in seen:
                context['rejected'].append({'row': row['prompt'][:80], 'reason': 'Duplicate prompt'})
                continue
            seen.add(key)
            output.append({**row, 'topic': topics.setdefault(row['topic'].casefold(), row['topic'])})
        if not output:
            raise ValidationError('No new questions remain after duplicate removal.')
        return output


class Process(PipelineStage):
    def __init__(self):
        super().__init__('Process')

    def run(self, records, context):
        return [{**{key: row[key] for key in ('topic','difficulty','prompt','options','correct','explanation')}, 'owner_id': context['user']['id'], 'active': True} for row in records]


class Store(PipelineStage):
    def __init__(self):
        super().__init__('Store')

    def run(self, records, context):
        return context['repository'].insert_many('questions', records)


class Serve(PipelineStage):
    def __init__(self):
        super().__init__('Serve / visualize')

    def run(self, records, context):
        context['summary'] = {'imported': len(records), 'topics': sorted({r['topic'] for r in records})}
        return records


def leaf_count(tree):
    """Recursively count items in the topic/difficulty hierarchy used in pipeline reports."""
    if isinstance(tree, dict):
        return sum(leaf_count(value) for value in tree.values())
    if isinstance(tree, list):
        return len(tree)
    raise ValidationError('A topic hierarchy must contain dictionaries or lists.')
