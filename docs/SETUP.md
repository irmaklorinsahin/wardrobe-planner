# Setup (first time)

## 1. Install (once)
- **Git** – https://git-scm.com/downloads
- **Python 3.12+** – https://www.python.org/downloads/ (Windows: tick *Add python.exe to PATH*)
- **PostgreSQL 16+** with pgAdmin – https://www.postgresql.org/download/
  Write down the password you choose for the `postgres` user. Keep port 5432.
- **VS Code** (recommended)

## 2. Get the project
Use a short folder (Windows has problems with long paths):
```powershell
mkdir C:\dev
cd C:\dev
git clone https://github.com/irmaklorinsahin/wardrobe-planner.git
cd wardrobe-planner
```
Tell git who you are, with your own GitHub noreply address (GitHub → Settings → Emails):
```powershell
git config --global user.name "Your Name"
git config --global user.email "ID+username@users.noreply.github.com"
```

## 3. Python environment
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
macOS: `python3 -m venv .venv` and `source .venv/bin/activate`.
If PowerShell says *running scripts is disabled*: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.

## 4. Settings
Copy `.env.example` to `.env` (`copy .env.example .env`) and put **your** PostgreSQL password in `DATABASE_URL`:
```
DATABASE_URL=postgresql://postgres:YOURPASSWORD@localhost:5432/wardrobe_planner
```
Never commit `.env`.

**Warning:** `init_db` deletes everything in the database named in `DATABASE_URL`.
If you already use `wardrobe_planner` for something else (e.g. the demo), choose another name.

## 5. Create the database
pgAdmin → Servers → PostgreSQL → right-click **Databases → Create → Database…** → name `wardrobe_planner` → Save.

## 6. Build tables + sample data, start the app
```powershell
python -m scripts.init_db
python -m scripts.seed
python run.py
```
Open http://127.0.0.1:5000 — you should see the FiveFits welcome page.
The database connection and the row count of every table are on `/admin/status` (log in as an admin).

## Problems
| Message | Fix |
|---|---|
| `password authentication failed` | wrong password in `.env` |
| `database "wardrobe_planner" does not exist` | step 5 |
| `No module named 'flask'` | activate the venv (step 3) |
| `connection refused` | PostgreSQL service is not running |
| `ERROR in database/...sql` | that SQL file has a mistake — the message says which line |
| `Address already in use` (port 5000) | `python -m flask --app run run --port 5002`, then open http://127.0.0.1:5002 |