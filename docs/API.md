# REST API

Authenticate through /login with cookies. GET /api/session returns a CSRF token. Every POST/PUT/PATCH/DELETE JSON request requires X-CSRF-Token. /api resources are JSON, while the existing HTML forms remain supported. Errors use {"error":"message"}. DELETE archives questions and returns 204; generated tests are immutable.

| Method | Path | Required role | Request | Example response shape | Description |
|---|---|---|---|---|---|
| GET | /api/session | Public | — | {user,csrf} | Session and CSRF token |
| GET | /api/questions | Instructor / chair | — | [{id,topic,prompt,...}] | Own bank; chair read access |
| GET | /api/questions/:id | Instructor / chair | — | {id,...question} | Question detail |
| POST | /api/questions | Authenticated owner | {topic,difficulty,prompt,options:[4 strings],correct:0..3,explanation} | {id,...question} | Create question |
| PUT | /api/questions/:id | Owner | Complete question fields | {id,...question} | Edit question |
| DELETE | /api/questions/:id | Owner | — | 204, no body | Archive, preserving exam snapshots |
| GET | /api/blueprints | Instructor / chair | — | [{id,specification,...}] | List reusable plans |
| POST | /api/blueprints | Authenticated owner | {title,description,specification:[{topic,easy,medium,hard}]} | {id,...blueprint} | Create plan |
| GET | /api/exams | Instructor / chair | — | [{id,sets,...}] | Saved immutable exams |
| POST | /api/exams | Authenticated owner | {title,course,specification,variants,shuffle,disjoint,duration,points,instructions} | {id,sets,...} | Validate and generate |
| GET | /api/pipeline/runs | Instructor / chair | — | [{status,stages,rejected,summary,...}] | Latest authorized reports |
| POST | /api/pipeline/import | Authenticated owner | {rows:[question objects]} or {rows:"CSV text"} | {status,stages,rejected,summary,...} | Run staged import |
| POST | /api/trivia/preview | Authenticated | {amount:1..20} | {source,license,questions:[]} | Preview cached external questions before review |

Statuses: 200 read/update, 201 create, 204 archive (Python), 400 invalid, 401 unauthenticated, 403 forbidden, 404 absent, 409 conflict, 413 oversized, 429 rate limit (where enforced), 500 unexpected and 503 unavailable integration.
