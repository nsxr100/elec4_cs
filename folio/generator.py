"""Validated table-of-specifications sampling and immutable exam snapshots."""
from dataclasses import dataclass
from copy import deepcopy
import secrets

DIFFICULTIES = ('easy', 'medium', 'hard')

class ValidationError(ValueError):
    pass

def integer(value, label, low, high):
    if isinstance(value, bool):
        raise ValidationError(f'{label} must be a whole number.')
    try:
        number = int(str(value))
    except (ValueError, TypeError):
        raise ValidationError(f'{label} must be a whole number.')
    if not low <= number <= high:
        raise ValidationError(f'{label} must be between {low} and {high}.')
    return number

def clean_text(value, label, maximum, required=True):
    if not isinstance(value, str):
        raise ValidationError(f'{label} must be text.')
    value = value.strip()
    if (required and not value) or len(value) > maximum:
        raise ValidationError(f'{label} is required and must be at most {maximum} characters.' if required else f'{label} must be at most {maximum} characters.')
    return value

def validate_question(data):
    topic = clean_text(data.get('topic'), 'Topic', 80)
    prompt = clean_text(data.get('prompt'), 'Question', 2000)
    difficulty = data.get('difficulty')
    if difficulty not in DIFFICULTIES:
        raise ValidationError('Choose Easy, Medium, or Hard.')
    options = data.get('options')
    if not isinstance(options, list) or len(options) != 4:
        raise ValidationError('Provide exactly four answer options.')
    options = [clean_text(o, 'Answer option', 500) for o in options]
    if len(set(options)) != 4:
        raise ValidationError('Answer options must be different.')
    return {'topic': topic, 'prompt': prompt, 'difficulty': difficulty,
            'options': options, 'correct': integer(data.get('correct'), 'Correct answer', 0, 3),
            'explanation': clean_text(data.get('explanation', ''), 'Explanation', 1000, False)}

def validate_specification(rows):
    if not isinstance(rows, list) or not rows or len(rows) > 30:
        raise ValidationError('Include between 1 and 30 specification rows.')
    result, seen = [], set()
    for row in rows:
        topic = clean_text(row.get('topic'), 'Topic', 80)
        if topic.casefold() in seen:
            raise ValidationError('Each topic may appear only once in the specification.')
        seen.add(topic.casefold())
        result.append({'topic': topic, **{d: integer(row.get(d, 0), f'{topic} / {d}', 0, 100) for d in DIFFICULTIES}})
    total = sum(row[d] for row in result for d in DIFFICULTIES)
    if not 1 <= total <= 100:
        raise ValidationError('A test must contain between 1 and 100 questions.')
    return result

@dataclass
class TestGenerator:
    """A set tracks selected IDs; lists/dictionaries preserve printable order."""
    questions: list
    rng: object = None

    def generate(self, specification, variants=2, shuffle_options=True, disjoint=False):
        specification = validate_specification(specification)
        variants = integer(variants, 'Number of sets', 1, 4)
        rng = self.rng or secrets.SystemRandom()
        active = [q for q in self.questions if q.get('active', True)]
        pools = {}
        for row in specification:
            for difficulty in DIFFICULTIES:
                count = row[difficulty]
                key = (row['topic'], difficulty)
                pools[key] = [q for q in active if q['topic'] == row['topic'] and q['difficulty'] == difficulty]
                required = count * variants if disjoint else count
                if len(pools[key]) < required:
                    raise ValidationError(f'{row["topic"]} / {difficulty}: need {required} active questions, but only {len(pools[key])} are available. Add questions or reduce the requested count.')
        sets, signatures, globally_used = [], set(), set()
        for version in range(variants):
            for attempt in range(60):
                selected = []
                for row in specification:
                    for difficulty in DIFFICULTIES:
                        pool = [q for q in pools[(row['topic'], difficulty)] if not disjoint or q['id'] not in globally_used]
                        selected.extend(rng.sample(pool, row[difficulty]))
                rng.shuffle(selected)
                items = []
                for q in selected:
                    order = list(range(4))
                    if shuffle_options:
                        rng.shuffle(order)
                    snapshot = {key: deepcopy(q[key]) for key in ('id', 'topic', 'difficulty', 'prompt', 'explanation')}
                    snapshot['options'] = [q['options'][i] for i in order]
                    snapshot['correct'] = order.index(q['correct'])
                    items.append(snapshot)
                signature = tuple((q['id'], tuple(q['options'])) for q in items)
                if signature not in signatures:
                    signatures.add(signature)
                    globally_used.update(q['id'] for q in selected)
                    sets.append({'label': chr(65 + version), 'questions': items})
                    break
            else:
                raise ValidationError('The bank cannot produce that many distinct sets with these settings. Enable choice shuffling, add questions, or request fewer sets.')
        return sets
