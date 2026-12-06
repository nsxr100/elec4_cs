# Repeatable verification

Run `python -m unittest discover -s tests -v`. Save output in docs/test-results.txt.

Covers generator distribution/uniqueness, answer-key remapping, snapshots, role isolation, HTML forms, CSRF, CSV atomicity, JSON CRUD, each pipeline stage, duplicate removal, failure logs, recursion, custom exceptions and mocked Trivia success/failure/cache/rate limits.

Cloud checks remain pending: create users of each role, test isolation against live RLS, registration/email confirmation, session expiry/refresh, schema/migrations, seeded counts, and question import/generation. Do not claim cloud verification from local mocks.
