"""Open Trivia DB sample import, CC BY-SA 4.0; no question is imported automatically."""
import html
import threading
import time
from copy import deepcopy
import requests
from .generator import ValidationError, integer, validate_question

_lock = threading.Lock()
_cache = {}
_last_request = 0


def fetch_questions(amount=5):
    global _last_request
    amount = integer(amount, 'Question count', 1, 20)
    with _lock:
        now = time.monotonic()
        if amount in _cache and now - _cache[amount][0] < 600:
            return deepcopy(_cache[amount][1])
        if now - _last_request < 5:
            raise ValidationError('Trivia service allows one request per five seconds. Please wait and retry.')
        _last_request = now
        try:
            response = requests.get('https://opentdb.com/api.php', params={'amount': amount, 'type': 'multiple'}, timeout=8)
            response.raise_for_status()
            payload = response.json()
            if payload.get('response_code') != 0:
                raise ValidationError('Trivia service could not supply those questions. Please try later.')
            output = []
            for row in payload['results']:
                output.append(validate_question({'topic': 'Trivia / ' + html.unescape(row['category']), 'difficulty': row['difficulty'], 'prompt': html.unescape(row['question']), 'options': [html.unescape(row['correct_answer']), *[html.unescape(x) for x in row['incorrect_answers']]], 'correct': 0, 'explanation': 'Source: Open Trivia DB, CC BY-SA 4.0. Instructor review required.'}))
            if not output:
                raise ValidationError('Trivia service returned no questions.')
        except (requests.RequestException, ValueError, KeyError, TypeError) as error:
            raise ValidationError('Trivia service is unavailable. Your existing bank is unchanged; try CSV import instead.') from error
        _cache[amount] = (now, output)
        return deepcopy(output)
