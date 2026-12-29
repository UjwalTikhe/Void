# DataMentor AI Desktop

This is the **native desktop client** for DataMentor AI. It is a PyQt6
application; it does not open a browser and does not depend on the React/Vite
frontend.

## Run it

From the repository root on Windows:

```powershell
cd D:\Capstone\Datamentor-AI\Project
.\desktop\desktop_venv\Scripts\python.exe .\desktop\main.py
```

Or use the convenience launcher:

```powershell
.\run_desktop.ps1
```

Or install the local client dependencies into a fresh environment:

```powershell
python -m pip install -e .\desktop
python .\desktop\main.py
```

A quick non-interactive check (safe for CI/headless machines) is:

```powershell
$env:QT_QPA_PLATFORM = "offscreen"
.\desktop\desktop_venv\Scripts\python.exe .\desktop\main.py --smoke-test
Remove-Item Env:QT_QPA_PLATFORM
```

## What works now

- Dark IDE-inspired shell similar to the supplied reference image.
- Native project navigation and project creation.
- Local CSV, TSV, and XLSX preview/profiling in a background worker thread.
- Legacy `.xls` support when the optional `desktop[excel]` dependencies are installed.
- Rows, columns, missingness, duplicates, inferred column types, and samples.
- Large files are explicitly marked as a capped preview rather than silently
  reporting a sample as a complete profile.
- Local assistant responses; no API key or network request is required.
- Settings dialog with Dark, Light, and System theme radio buttons, accent
  color, font size, compact spacing, server URL/timeout, and workspace
  behavior preferences.
- Data Console, lightweight code editor, and read-only Git status panel.
- Optional FastAPI bridge for server-backed chat and decision analysis.
- Local account dialogs are loaded only when explicitly requested.
- Projects and profile metadata are stored atomically in
  `%USERPROFILE%\.datamentor\workspace.json`.

Optional settings can be placed in `desktop/.env`; start from
`desktop/.env.example`. The desktop configuration reads this file without
requiring `python-dotenv`.

The optional `backend` dependency group can be installed later if the desktop
bridge to the existing FastAPI/analysis engines is enabled. The shell itself
must remain runnable when MongoDB, Redis, and the web application are stopped.

To enable the optional bridge locally:

```powershell
Copy-Item .env.example .env
docker compose up -d mongodb redis
cd backend
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload
```

Then use **File → Server connectivity**, test the URL, and sign in to the
server account before using server chat or server analysis.

## Settings and theme

Open **File → Settings** (or press `Ctrl+,`). The Appearance tab includes
Dark, Light, and System radio buttons, an accent color picker, font size, and
compact spacing. The quick **View → Theme** menu switches modes immediately
and persists the choice.

## Local IDE tools

- **Terminal → New data console** (`Ctrl` + backtick) runs one-shot Python,
  PowerShell, CMD, or Bash commands asynchronously.
- **File → Open code editor** (`Ctrl+Shift+E`) opens a lightweight syntax-
  highlighted local editor.
- **View → Repository status** shows a read-only Git branch, working tree, and
  recent history.

## Black-screen checklist

1. Start the **desktop** entry point above, not `frontend/` or a Vite URL.
2. Check that `PyQt6` imports in the same Python environment.
3. Run `--smoke-test` to separate an environment/import problem from a UI
   rendering problem.
4. If the window is blank, set `DATAMENTOR_DEBUG=1` and inspect the console
   traceback. Startup does not perform network requests or scan the repository.
5. Do not point the client at a browser cache or a remote `file://` page; this
   application is rendered by Qt widgets.

## Tests

```powershell
.\desktop\desktop_venv\Scripts\python.exe -m pytest .\desktop\tests
```
