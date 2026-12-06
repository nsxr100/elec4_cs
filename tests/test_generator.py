import unittest
import tempfile
from pathlib import Path
import random
from collections import Counter
from copy import deepcopy
from folio.generator import TestGenerator as ExamGenerator, ValidationError, validate_question, validate_specification
from folio.seed import seed_records, DEFAULT_SPEC

class GeneratorTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp_path = Path(self.temp.name)

    def test_exact_balance_unique_questions_and_correct_shuffled_keys(self):
        bank = seed_records()
        original = {q['id']: q for q in bank}
        variants = ExamGenerator(bank, random.Random(42)).generate(DEFAULT_SPEC, 4)
        assert len(variants) == 4
        for variant in variants:
            assert len(variant['questions']) == 12
            assert len({q['id'] for q in variant['questions']}) == 12
            counts = Counter(((q['topic'], q['difficulty']) for q in variant['questions']))
            for row in DEFAULT_SPEC:
                for level in ('easy', 'medium', 'hard'):
                    assert counts[row['topic'], level] == row[level]
            for question in variant['questions']:
                source = original[question['id']]
                assert question['options'][question['correct']] == source['options'][source['correct']]
        assert len({tuple(((q['id'], tuple(q['options'])) for q in v['questions'])) for v in variants}) == 4

    def test_disjoint_sets_and_archived_exclusion(self):
        bank = seed_records()
        spec = [{'topic': 'Python fundamentals', 'easy': 1, 'medium': 1, 'hard': 1}]
        bank[0]['active'] = False
        sets = ExamGenerator(bank, random.Random(8)).generate(spec, 3, True, True)
        ids = [q['id'] for s in sets for q in s['questions']]
        assert len(ids) == len(set(ids))
        assert bank[0]['id'] not in ids

    def test_shortage_fails_before_producing_any_exam(self):
        bank = seed_records()
        with self.assertRaisesRegex(ValidationError, 'need 8 active questions'):
            ExamGenerator(bank).generate(DEFAULT_SPEC, 4, True, True)

    def test_snapshots_are_detached_from_mutable_bank(self):
        bank = seed_records()
        sets = ExamGenerator(bank, random.Random(1)).generate(DEFAULT_SPEC, 1)
        before = deepcopy(sets)
        for q in bank:
            q['prompt'] = 'Changed'
            q['options'][0] = 'Modified'
        assert sets == before

    def test_invalid_specifications(self):
        for rows in [[], [{'topic': 'A', 'easy': 0, 'medium': 0, 'hard': 0}], [{'topic': 'A', 'easy': 101}], [{'topic': 'A', 'easy': 1}, {'topic': 'a', 'easy': 1}], [{'topic': 'A', 'easy': '1.5'}]]:
            with self.subTest(rows=rows):
                with self.assertRaises(ValidationError):
                    validate_specification(rows)

    def test_distinct_set_failure_has_a_clear_message(self):
        bank = seed_records()[:1]
        with self.assertRaisesRegex(ValidationError, 'distinct sets'):
            ExamGenerator(bank).generate([{'topic': bank[0]['topic'], 'easy': 1, 'medium': 0, 'hard': 0}], 2, False)

    def test_question_validation(self):
        for change in [{'prompt': ''}, {'difficulty': 'impossible'}, {'correct': 4}, {'options': ['a'] * 4}, {'options': ['a', 'b', 'c']}, {'topic': None}]:
            with self.subTest(change=change):
                q = seed_records()[0]
                with self.assertRaises(ValidationError):
                    validate_question({**q, **change})
