# Folio student assessments: implementation and rollout

## What is included

- Registration offers Student or Instructor. Existing instructors and chairs retain their roles; chair access still requires the administrator. Students get an assessment-only navigation and cannot open instructor HTML routes, question/exam REST APIs, bank exports or answer-key PDFs.
- Instructors assign an immutable generated-test snapshot to 1–100 student emails. Students must register using exactly the assigned email and select Student. Assignments can be created before registration. Emails are not Google OAuth test users; only the sending mailbox authorizes Gmail.
- Practice and graded assessments each allow one attempt per assignment. To offer a retake or follow-up, assign a new assessment. A secure random generated set is selected at start.
- Duration comes from the saved test. An availability deadline is selected in the instructor's local timezone and saved as UTC. The attempt deadline is the earlier of its duration and the availability deadline. Refreshing or resuming never restarts it.
- Answers save after every choice. The UI confirms saves and warns about failed saves. The server ignores changes arriving after the deadline or submission. Closing a browser does not pause the timer. The background worker finalizes overdue attempts using saved answers; any assessment request also checks expiry.
- Scores and per-topic results are calculated by Python. Each correct answer earns the generated test's points value; blank answers earn zero. Passing percentage is configurable. Reports show correct/total, percentage, topic strengths and topics to review; average percentage is a descriptive average of available attempts, not a standardized measure of learning improvement across different tests.
- Practice feedback appears after submission. For graded tests, Close assessment & release feedback closes access, finishes active attempts using saved answers, and then releases results, explanations and keys. This deliberately ends all remaining attempts. Students cannot receive scores, keys or explanations before release.
- Instructors can see their own submitted student results; chair access to source banks remains as before, but assignment reports are limited to assignments created by the signed-in account.
- New assignment and released-result emails include encouragement and a concrete next step. Events enter a durable outbox even when delivery is disabled. No signup/password/email-change messages use this integration; Supabase Auth handles authentication independently.
- Student study guide uses Groq for concept explanations, released topic results and Folio usage. It receives the student's question and up to eight released result summaries, not stored names, emails, source questions or answer keys. The question itself may contain whatever the student types; the UI discloses provider sharing. No conversation history is sent. Guide access is blocked while that student has an active attempt. It is not a proctoring system and cannot stop use of other websites or accounts.
- Chat limits: 500-character questions, 15-second spacing and 30 attempted requests per account per UTC day, persisted across restarts. Failed provider calls count. Provider rate limits still apply; failures have readable messages.
- Interactive Open Trivia DB challenge: five multiple-choice questions, shuffled answer positions, server-side first-answer scoring, immediate feedback and round score. It is general-knowledge practice, never an assessment grade or automatic bank import. Existing instructor review/import remains separate. Rounds expire after 30 minutes. Provider cache can repeat questions for ten minutes.
- CSV formatter: template download, header aliases, spacing normalization, uppercase A–D answers, lowercase difficulty, editable CSV, first-50-row table preview, all-row validation, row-specific fixes, duplicate detection, formatted download and atomic import. Limit 400 KB / 500 rows. Unknown columns are omitted with a notice. Missing columns require renaming to the template; this release does not provide arbitrary drag-and-drop column mapping. Invalid files never partially import. Spreadsheet formula prefixes are escaped on download.
- Import pipeline UI renders readable counts and row fixes instead of raw JSON. Unexpected server exceptions stay in server logs and produce a generic user message.
- Actual PDF downloads for student test copies, separate instructor keys and authorized performance reports. PDFs embed a font, wrap long text, keep question blocks together where they fit and number pages. Existing browser print remains available.

## Architecture and persistence

Browser -> Flask session + CSRF + role/ownership authorization -> assessment transition -> durable private storage.

Existing question banks and immutable generated exams continue using authenticated Supabase REST with RLS. New assignment snapshots, attempts, grading, trivia rounds, chat counters and notification outbox use a private backend-only assessment store. This is necessary because source exam JSON contains answer keys, which must never be readable by a student through REST.

- Local demo: `data/assessments.sqlite`, independent of `folio.sqlite`.
- Supabase: `folio_private.assessment_state`, accessed using the existing private PostgreSQL connection configured as SESSION_DATABASE_URL. Migration 004 expands the runtime role to read/update this one table. It gets no new access to public question banks or auth.users. This connection now supports sessions AND private assessment state; never expose it to browser code.
- Each transition uses SQLite BEGIN IMMEDIATE or PostgreSQL SELECT FOR UPDATE. This serializes changes across web/mail workers and makes start/resume, final submission, release and outbox claims consistent. Provider network calls occur after releasing database locks.
- The study-sized implementation keeps private assessment state in a single JSON document. Operations serialize and load that document. It suits the current classroom project, not large concurrent institutions; split into indexed relational tables and archive records before substantially scaling.
- No service-role Supabase key is used. Do not add folio_private to exposed Data API schemas.

## Before running on Render

1. Back up your existing database using your usual Supabase backup workflow.
2. In the Folio Supabase project SQL Editor, run `supabase/migrations/004-assessments.sql` as project administrator. It assumes schema.sql and migrations 002 and 003 already exist. It preserves existing users, banks and exams. For a new project apply schema.sql, then migrations 002, 003, 004 in order.
3. Add GROQ_API_KEY, GROQ_MODEL, GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN and GMAIL_SENDER to Render Environment using the local configured values. Use raw values without surrounding quote characters in Render fields. Set APP_ORIGIN to your actual deployed HTTPS origin, for example https://folio-cs-py.onrender.com. Local .env is ignored by Git and is not uploaded by a commit.
4. Keep NOTIFICATION_MAIL_MODE=disabled while reviewing assignment and result behavior. Disabled mode retains pending notifications; enabling later will deliver that backlog. Use only intended demo recipients during setup.
5. Install dependencies: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Render runs its existing pip build command.
6. Run `.\.venv\Scripts\python.exe -m scripts.check_deployment`. This performs read-only auth/session/assessment-storage preflight and prints no credentials. Resolve failures before using the deployed assessment flow.
7. Commit/push the intended source changes and deploy. No automatic commit or deployment was performed as part of implementation.
8. Create one Student account, generate a small test as Instructor, assign it to that student's exact registered email, and test a practice attempt followed by a graded attempt. Confirm keys stay hidden until release. Test a second student who was not assigned the test and verify access is denied.
9. Set NOTIFICATION_MAIL_MODE=gmail and restart the app when ready for real delivery. The in-process worker polls every 15 seconds while the app is running, finalizes expired attempts and delivers up to 50 queued emails per pass. Free Render services may sleep: mail is delayed while asleep and resumes after wake-up. Use an always-on service or scheduled worker for dependable delivery timing.

## Mail operations

Inspect counts without sending while mode is disabled:

```powershell
.\.venv\Scripts\python.exe -m scripts.deliver_notifications
```

The same command delivers pending messages when mode is gmail. It can be run by a scheduled worker; claims serialize across processes. A successful Gmail response marks sent. Delivery failures/timeouts become uncertain; a crash after a claim may leave sending. Neither is automatically retried because the provider might already have sent the email. Inspect the sending mailbox and private outbox as administrator before manually resolving a specific record. Message-ID is deterministic but does not guarantee provider deduplication.

The instructor assessment screen shows counts for notifications belonging to that instructor's assignments. Students cannot inspect the outbox. Do not put SMTP passwords, OAuth secrets or keys in source files, screenshots, logs or .env.example.

## Route additions

| Method | Route | Purpose |
|---|---|---|
| GET/POST | /assessments | Student dashboard or instructor assignment creation |
| POST | /assessments/<id>/start | Assigned student starts/resumes one attempt |
| POST | /assessments/<id>/release | Owner closes assignment and releases feedback |
| GET/POST | /attempts/<id> | Student's own attempt; autosave/submit JSON or form |
| GET | /assessments/report.pdf | Authorized performance PDF |
| POST | /api/student/chat | Student study guide; blocked during active attempt |
| GET | /trivia | Interactive challenge |
| POST | /api/trivia/play | Start a five-question round |
| POST | /api/trivia/answer | Score first answer server-side |
| GET/POST | /bank/format | Instructor CSV preparation, validation, download/import |
| GET | /exams/<id>/export.pdf | Authorized test copy; ?key=1 for separate instructor key |

All writes require the session's CSRF token. IDs alone never authorize access.

## Verification

Implementation verification: 46 tests and 14 subtests passed, JavaScript syntax checks passed, dependencies passed pip check, and the two-page sample PDF was visually reviewed. Live read-only preflight confirmed Supabase Auth HTTP 200 and migration 004 absent; no cloud migration or production data change was performed.

Run `.\.venv\Scripts\python.exe -m pytest -q`. New coverage includes student route restrictions, assignment targeting, cross-account attempt denial, refresh/resume deadlines, hidden unreleased keys, autosave, immutable submissions, late-answer rejection, practice feedback, release/notification idempotency, limited chatbot evidence, CSV import, interactive trivia scoring and PDF responses. Provider calls are mocked in automated tests; no test sends actual email. The local browser workflow was also exercised using isolated disposable study accounts, with no production data changes.

Live PostgreSQL migration/RLS and actual email delivery must still be checked after migration on your deployment. Local SQLite tests do not prove PostgreSQL permissions.

Provider references: [Groq API compatibility](https://console.groq.com/docs/openai), [Gmail message sending](https://developers.google.com/workspace/gmail/api/guides/sending), [Open Trivia DB documentation and license](https://opentdb.com/api_config.php).
