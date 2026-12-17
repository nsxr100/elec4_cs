# Folio â€” Exam Item Bank & Randomized Test Generator

## 1. Project and live URL

Render preparation: [deployment guide](docs/DEPLOYMENT-HANDOFF.md) and
[render.yaml](render.yaml). Cloud mode now stores sessions privately in PostgreSQL;
set SESSION_DATABASE_URL after applying migration 003. No live deployment yet.


Folio â€” Exam Item Bank & Randomized Test Generator

ELEC 4 Â· CS-10 Â· IV-BSIT C. **Live URL: not deployed (intentionally deferred).**

Repository: https://github.com/nsxr100/folio-cs10-elec4 Â· Implementation branch: `requirements-completion`. [Review PR](https://github.com/nsxr100/folio-cs10-elec4/pull/1) is open for genuine teammate review before merge. Local implementation and tests are ready for review; cloud credentials and real provider verification are pending.

## 2. Problem, objectives and users

Instructors need reusable question banks and balanced test versions without leaking answer keys. Program chairs need scoped review. Objectives: organize questions, enforce specifications, generate unique sets, preserve usage history and export printable papers.

## 3. Features and screenshots

Question bank; reusable specifications; 1â€“4 randomized test sets; remapped answer keys; immutable history; CSV import/export; printable student/key copies; staged import; reviewed external sample import; local hashed-password registration.

![Desktop](docs/evidence/after-desktop.png)

![Phone](docs/evidence/after-mobile.png)

![Pipeline](docs/evidence/pipeline-desktop.png)

## 4. Tech stack and installed modules

Python 3.11+, Flask/Jinja, SQLite for local storage, requests, python-dotenv and Waitress; native unittest/unittest.mock. Hosted database adapter: Supabase PostgreSQL/Auth. Browser JavaScript is only UI behavior; no Node backend or processing.

Installed module snapshot (requirements-lock.txt):
```text
blinker==1.9.0
certifi==2026.11.20
charset-normalizer==3.5.3
click==8.5.1
colorama==0.4.6
Flask==3.1.3
idna==3.20
iniconfig==2.3.1
itsdangerous==2.2.0
Jinja2==3.1.6
MarkupSafe==3.0.4
packaging==26.4
pluggy==1.7.0
Pygments==2.21.0
pytest==9.2.0
python-dotenv==1.2.4
requests==2.34.2
urllib3==2.8.0
waitress==3.0.2
Werkzeug==3.1.9

```
Hosting: not configured.

## 5. System architecture

Open [/architecture](/architecture) when running, or [docs/architecture.html](docs/architecture.html). Includes statuses, connected layers, deployment flow and two runtime flows; light/dark and phone layouts.

```mermaid
flowchart TD
 U[Authenticated users] --> F[Browser interface]
 F --> B[Validated backend]
 B --> D[(Local store or Supabase)]
 B --> E[External API]
 L[Local changes] --> G[Git and reviewed PRs]
 G --> H[Future hosting - not deployed]
```


## 6. Processing pipeline

# Question import pipeline

```mermaid
flowchart LR
 A[Acquire CSV or reviewed Trivia items] --> B[Validate types and ranges]
 B -->|invalid| X[Failed run with reasons]
 B -->|valid| C[Clean formats and duplicates]
 C --> D[Process owner and active state]
 D --> E[(Store question records)]
 E --> F[Serve API and Pipeline page]
```

The runner stores a private report with stage status, records in/out, milliseconds and rejection reasons. Invalid rows stop the run before storage; duplicate prompts are removed with reasons. The Model stage is omitted because this is not an ML project. `leaf_count` recursively summarizes topic/difficulty groups in successful runs.

Open /pipeline to preview external items, review/import or upload CSV. Each stage is a distinct subclass, and every run stores status, counts, timing and rejection reasons. Invalid rows prevent writes; duplicates are removed and logged. No ML model is required.


## 7. Course topics map

| Required topic | File / function evidence |
|---|---|
| Variables, types, operators, input and comments | folio/generator.py: integer, validate_specification, TestGenerator.generate |
| Strings, selection and loops | folio/generator.py: clean_text/validate_question; pipeline/stages.py: Validate/Clean |
| Lists, tuples and dictionaries | folio/generator.py: DIFFICULTIES, pools, signatures, snapshots |
| Functions, modules and sets | pipeline/stages.py; folio/generator.py: duplicate detection and signatures |
| Exceptions, file I/O, recursion | ValidationError/StorageError; pipeline/run.py reads CSV; leaf_count recursively totals topic/difficulty trees; runner uses try/except/else/finally |
| Classes, objects, methods, constructor, protected/private | pipeline/stages.py: PipelineStage.__init__, _name and __runs; TestGenerator |
| Inheritance and polymorphism | PipelineStage abstract interface; Acquire/Validate/Clean/Process/Store/Serve override run; runner calls execute uniformly |
| Git and GitHub collaboration | docs/GITHUB.md; authentic member commits and reviewed PRs remain a group responsibility |


## 8. REST API

Authenticate through /login with cookies. GET /api/session returns a CSRF token. Every POST/PUT/PATCH/DELETE JSON request requires X-CSRF-Token. /api resources are JSON, while the existing HTML forms remain supported. Errors use {"error":"message"}. DELETE archives questions and returns 204; generated tests are immutable.

| Method | Path | Required role | Request | Example response shape | Description |
|---|---|---|---|---|---|
| GET | /api/session | Public | â€” | {user,csrf} | Session and CSRF token |
| GET | /api/questions | Instructor / chair | â€” | [{id,topic,prompt,...}] | Own bank; chair read access |
| GET | /api/questions/:id | Instructor / chair | â€” | {id,...question} | Question detail |
| POST | /api/questions | Authenticated owner | {topic,difficulty,prompt,options:[4 strings],correct:0..3,explanation} | {id,...question} | Create question |
| PUT | /api/questions/:id | Owner | Complete question fields | {id,...question} | Edit question |
| DELETE | /api/questions/:id | Owner | â€” | 204, no body | Archive, preserving exam snapshots |
| GET | /api/blueprints | Instructor / chair | â€” | [{id,specification,...}] | List reusable plans |
| POST | /api/blueprints | Authenticated owner | {title,description,specification:[{topic,easy,medium,hard}]} | {id,...blueprint} | Create plan |
| GET | /api/exams | Instructor / chair | â€” | [{id,sets,...}] | Saved immutable exams |
| POST | /api/exams | Authenticated owner | {title,course,specification,variants,shuffle,disjoint,duration,points,instructions} | {id,sets,...} | Validate and generate |
| GET | /api/pipeline/runs | Instructor / chair | â€” | [{status,stages,rejected,summary,...}] | Latest authorized reports |
| POST | /api/pipeline/import | Authenticated owner | {rows:[question objects]} or {rows:"CSV text"} | {status,stages,rejected,summary,...} | Run staged import |
| POST | /api/trivia/preview | Authenticated | {amount:1..20} | {source,license,questions:[]} | Preview cached external questions before review |

Statuses: 200 read/update, 201 create, 204 archive (Python), 400 invalid, 401 unauthenticated, 403 forbidden, 404 absent, 409 conflict, 413 oversized, 429 rate limit (where enforced), 500 unexpected and 503 unavailable integration.


## 9. External APIs and payments

[Open Trivia DB](https://opentdb.com/api_config.php): keyless sample MCQ previews, 10-minute cache, eight-second timeout, five-second minimum request interval, HTML decoding, review before import. Content: CC BY-SA 4.0; attribution stored with imported questions. No payment functionality is required for this case study.

## 10. Installation and local run

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip list
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m scripts.seed
.\.venv\Scripts\python.exe run.py
```
Open http://127.0.0.1:5000. If using an activated environment, use `python` directly. `python -m pipeline.run` imports data/raw/questions.csv through the same pipeline. Repeating the import safely rejects already imported questions. `python -m http.server` cannot run this backend.


## 11. Environment variables

| Variable | Default / purpose |
|---|---|
| SESSION_DATABASE_URL | Required in Supabase mode; restricted private session-store connection |
| DATA_DIR | Optional local runtime directory |
| DATA_MODE | demo |
| HOST | 127.0.0.1 |
| PORT | 5000 |
| SUPABASE_URL | Blank; supply locally only when using that service |
| SUPABASE_PUBLISHABLE_KEY | Blank; supply locally only when using that service |
| SECRET_KEY | Blank; supply locally only when using that service |
| COOKIE_SECURE | 0 |
| SUPABASE_SEED_SECRET | Blank; supply locally only when using that service |
| SEED_CONFIRM | Blank; supply locally only when using that service |

Never commit a filled .env, database connection URL or seed/admin credential. The optional SUPABASE_SEED_SECRET is used only by the standalone dedicated-test-project seeder, never by the web app. Normal authenticated Supabase access uses the publishable key and RLS.

## 12. Database and sample data

```mermaid
erDiagram
 PROFILES ||--o{ QUESTIONS : owns
 PROFILES ||--o{ BLUEPRINTS : owns
 PROFILES ||--o{ EXAMS : owns
 PROFILES ||--o{ PIPELINE_RUNS : runs
```

Apply supabase/schema.sql followed by numbered files in supabase/migrations.

Local seed: `python -m scripts.seed`. Non-destructive and repeatable; existing records are preserved.

Fresh presentation seed counts: profiles: 40 (20 instructors, 20 chairs); questions: 740+; blueprints: 20; exams: 20; pipeline_runs: 20+. Subsequent real usage increases counts.

Test login: `instructor01@example.test` or `chair01@example.test`; password `StudyOnly!2026`. Accounts 01â€“20 exist per role; passwords are hashed. These credentials belong only to fictional local/test users. Built-in quick demo identities remain available.

Cloud seed: `python -m scripts.cloud_seed` on a dedicated test project, with SUPABASE_SEED_SECRET and SEED_CONFIRM=DEDICATED_TEST_PROJECT supplied locally. Cloud seeding is prepared, not executed or verified without your project. Existing account passwords are not overwritten.

Local data is intentionally ignored by Git; recreate it with the seed command.

## 13. Testing and evidence

`python -m unittest discover -s tests -v` runs native tests. See [actual test output](docs/test-results.txt), [test plan](docs/TESTING.md) and [browser checks](docs/UI-CHECKS.md). External services are mocked in automated tests.

![Saved test report](docs/evidence/test-results.png)

Supabase Auth and provider callbacks still require verification against your real test project.

## 14. Deployment handoff

Deployment is deliberately not performed. See [handoff](docs/DEPLOYMENT-HANDOFF.md). Set the eventual URL in this README, GitHub About and the group sign-up Remarks. Local-only success is not proof of deployment.

## 15. AI first pass versus engineered

| Area | First pass | Engineered |
|---|---|---|
| Code structure | Single function / page | Routes, services, persistence, tests |
| Readability | Minimal structure | Named domain operations |
| Validation | No domain checks | Server validation and role checks |
| Error handling | Unhandled invalid inputs | Friendly failures and saved run errors |
| Security | No authenticated workflow | Scoped records and secret separation |
| Accessibility | Generic controls | Labels, status regions, keyboard controls |
| Responsiveness | Fixed width | Desktop and phone layouts |
| Performance | No domain caching / rounding | Cached API calls and exact domain calculations |
| Tests | Fails negative/boundary contracts | Native runner and comparison output |
| Documentation | Baseline prompt only | Setup, API, architecture and evidence |

![Before](docs/evidence/before-desktop.png)

![After](docs/evidence/after-desktop.png)

Open /compare. Baseline created during this update, not historic evidence. Kept in ai-slop/ and never served publicly as executable code. Run `python -m scripts.compare`; results are in docs/comparison-results.json. Expected baseline failures do not fail the production suite.

## 16. AI usage disclosure

OpenAI Codex assisted with the application foundation, requirements audit, code, tests, documentation and local visual QA. The Sites skill supplied local-only development guidance; PDF skill was used to read the requirements. Group members must review and understand the code and personally contribute genuine work. AI-generated work and commits made during this update are not evidence of all three members independently developing the system.

## 17. Contributors

| Name | GitHub username | Actual contribution |
|---|---|---|
| James Patrick Cabaluna | To supply | To record after personal worke |
| Carl Justen Earl Sison | To supply | To record after personal work |
| Kyerbie Adam Bautista | nsxr100 (existing account) | Project owner; personally review and explain AI-assisted changes |

See [collaboration guide](docs/GITHUB.md), [presentation outline](docs/PRESENTATION.md), and [slides](docs/presentation.html). Speaking parts and personal contributions must be completed by the members themselves.

## Student assessments update

Student accounts, timed assignments, performance feedback, Gmail notifications, Groq study guidance, interactive trivia, CSV formatter and PDF downloads are documented in [the implementation and deployment guide](docs/STUDENT-ASSESSMENTS.md). Apply migration 004 before deploying this release.
