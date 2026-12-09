# Start here

Open a terminal in this folder.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m scripts.seed
.\.venv\Scripts\python.exe run.py
```

Open http://127.0.0.1:5000. Installation on a fresh PC is in README.md.

Instructor / chair accounts 01–20: instructor01@example.test or chair01@example.test; password `StudyOnly!2026`. Quick demo identities also work.

Read docs/REQUIREMENTS-STATUS.md for what is verified and what still needs your accounts or personal group work. Open /architecture and /compare and /pipeline. Presentation outline and local HTML slides: docs/PRESENTATION.md and docs/presentation.html.

Do not treat local simulated payments or mock tests as live provider evidence. No deployment has been made.

For Render + Supabase setup, follow docs/DEPLOYMENT-HANDOFF.md. The Blueprint is render.yaml. Cloud sessions require migration 003 and SESSION_DATABASE_URL.
