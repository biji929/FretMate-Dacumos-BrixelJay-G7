# FretMate: Guitar Practice & Skill-Analytics Platform

**Live Deployed Application (HTTPS):** [https://fretmateim.onrender.com](https://fretmateim.onrender.com)  
**Official GitHub Repository (Public):** [https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7)  
**Final SRS/SDD (PD4):** [`docs/FretMate-Dacumos-BrixelJay-G7-SRS.pdf`](docs/FretMate-Dacumos-BrixelJay-G7-SRS.pdf)  
**PD3 Hardening Report:** [`docs/FretMate-Dacumos-BrixelJay-G7-PD3.pdf`](docs/FretMate-Dacumos-BrixelJay-G7-PD3.pdf)  
**PD2 Completion Report:** [`docs/FretMate-Dacumos-BrixelJay-G7-PD2.pdf`](docs/FretMate-Dacumos-BrixelJay-G7-PD2.pdf)  

**Course:** Information Management 2 (IM2) — Section G7  
**Institution:** Cebu Institute of Technology - University (CIT-U)  
**Developer / Student:** Brixel Jay Dacumos  
**Academic Year:** 2026–2027  

---

## 📌 Project Overview
**FretMate** is a cloud-deployed web-based guitar practice companion and skill-analytics platform built for self-directed guitarists (students) and music instructors. It centralizes structured practice session logging (full CRUD), 7-day Chart.js skill analytics, a 58-chord library with a 15-fret interactive SVG Fretboard Explorer (with Web Audio pluck synthesis), a 26-song repertoire featuring a real-time chord transposer and fullscreen Stage Presenter HUD, a Web Audio chromatic tuner, a lookahead digital metronome, and role-based Instructor oversight.

*(Note: Free Render instances may sleep after periods of inactivity—the very first load after sleep may take ~30–50 seconds to wake up.)*

---

## 🔑 Test Accounts (Live on `https://fretmateim.onrender.com`)

| Role | Username | Email | Password | Verified Portals & Privileges |
| :--- | :--- | :--- | :--- | :--- |
| **Student (Guitarist)** | `guitarist_user` | `guitarist@fretmate.test` | `Testpass123!` | Guitarist Dashboard, Practice Logger CRUD & CSV export, Fretboard Explorer, Song Library & Transposer, Tuner, Metronome, Profile. |
| **Instructor (Admin)** | `instructor_user` | `instructor@fretmate.test` | `Testpass123!` | Instructor Dashboard, Student Roster, read-only Student Progress drill-down (`/instructor/student/<id>/`), Django Admin (`/admin/`). |
| **Guest Explorer** | One-Click Guest | — | None required | Instant sandbox experience via **Continue as Guest** on `/login/` or `/`, with automatic progress transfer upon upgrading via `/register/`. |

---

## 🎯 Implemented System Features (v1.0 Deployed)

### Core Feature — Practice Session Logging & Skill Management (Full CRUD Vertical Slice)
- **Create (`POST /logger/`):** Manual practice log (Duration `1–600` min, Focus Area `Chords | Songs | Scales | Rhythm`, Notes) with Quick Presets (`15m/30m/45m/60m`) and a phased **Guided Workout Timer** (`15/30/45` min).
- **Read & Export (`GET /logger/`, `GET /logger/<id>/`, `GET /export/practice-csv/`):** Recent History feed, single-session JSON fetch, and CSV export with spreadsheet formula-injection sanitization.
- **Update (`POST /logger/<id>/update/`):** Pre-filled **Edit Practice Session** modal with server-side validation and atomic DB saves.
- **Delete (`POST /logger/<id>/delete/`):** Explicit confirmation modal before permanent deletion.
- **Hardened Rules & Isolation (PD3):** 1,440-minute daily total cap, PostgreSQL `CheckConstraint`/`UniqueConstraint`/`PROTECT`, strict `user=request.user` isolation, XSS-safe DOM updates, CSRF + POST-only mutations, and custom `404`/`500`/`403` error pages.

### Standard Features & Guitar Utilities
- **Account & Auth (`/register/`, `/login/`, `/logout/`):** Structured Red & Black segmented auth UI with Show/Hide password eye toggles, two-step **Student / Instructor** role-first sign-in validation, guest progress migration, and POST-only logout with guest cleanup (`cleanup_guests`).
- **Role-Based Dashboards (`/dashboard/guitarist/`, `/dashboard/instructor/`):** Chart.js 7-day trend & focus distribution, streaks, weekly goal progress, and read-only Instructor student drill-downs.
- **Interactive 16-Fret Guitar Chords & Scale Explorer (`/library/`):** 58 database chords across 12 keys (Diatonic Number System), new **Guitar Chords (144)** 16-fret horizontal SVG neck (`Fretboard` ↔ `Diagrams` views, `Voicing 1/3` stepper, `All Neck Tones`, `Notes`/`Intervals`, Web Audio strumming & ear tuning), 15-fret Scale Explorer, and Learning/Mastered tracking.
- **Song Repertoire (`/songs/`):** 26 songs with real-time semitone transposer, capo calculator, Stage Presenter HUD, and YouTube backing embeds.
- **Chromatic Tuner & Metronome (`/tuner/`, `/metronome/`):** Client-side Web Audio API DSP utilities.
- **Role-Tailored Profile & Live Landing Telemetry (`/profile/`, `/`):** View/edit profile details (Guitar Skill Tier & Weekly Practice Target shown/editable for Students only; cleanly hidden and server-blocked for Instructors), live PostgreSQL telemetry bar on `/`, Light/Dark theme toggle, and user dropdown menu.

---

## 🚀 Production Deployment Steps (Render + Supabase PostgreSQL)

FretMate is deployed publicly over HTTPS on **Render** connected to **Supabase Managed PostgreSQL 17.11**:

1. **Hosted PostgreSQL Database (Supabase):**
   - Created the `FretMate` PostgreSQL 17.11 project on [Supabase](https://supabase.com) (Northeast Asia / Tokyo region).
   - Obtained the IPv4-compatible **Session Pooler** connection URI (`port 5432`) from **Supabase → Connect → Session pooler**.
2. **Production Django Hardening (`deploy/production-settings`):**
   - Configured [fretmate_project/settings.py](fretmate_project/settings.py) to load `DEBUG=False`, `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS` (`https://*.onrender.com` + `RENDER_EXTERNAL_HOSTNAME`) strictly from environment variables.
   - Enabled HTTPS proxy & security headers (`SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, HSTS, `X_FRAME_OPTIONS='DENY'`).
   - Configured WhiteNoise (`CompressedStaticFilesStorage`) for static files and custom `404.html` / `500.html` / `403.html` error handlers.
   - Added [build.sh](build.sh) (runs `pip install`, `collectstatic --no-input`, `migrate --no-input`, and `seed_data`), [render.yaml](render.yaml), and [.python-version](.python-version) (`3.12.8`).
3. **Render Web Service Provisioning:**
   - Connected GitHub repository `biji929/FretMate-Dacumos-BrixelJay-G7` (`main` branch) to a free **Render Web Service**.
   - Set **Build Command:** `bash build.sh` and **Start Command:** `gunicorn fretmate_project.wsgi:application --bind 0.0.0.0:$PORT --workers 2`.
   - Configured production environment variables in Render Dashboard (`DEBUG=False`, `ENABLE_HTTPS_COOKIES=True`, generated `SECRET_KEY`, `ALLOWED_HOSTS=.onrender.com,localhost,127.0.0.1`, `CSRF_TRUSTED_ORIGINS=https://*.onrender.com`, `PYTHON_VERSION=3.12.8`, and `DATABASE_URL` pointing to Supabase PostgreSQL).
4. **Live Production Verification:**
   - Verified `https://fretmateim.onrender.com/` (`200 OK`), `/login/`, `/register/`, `/static/images/logo.svg`, and custom `404` page on invalid routes (`/nonexistent-pd4-check-404/` → `404` with zero debug tracebacks).
   - Verified Supabase PostgreSQL persistence and Django Admin (`/admin/`) access using `instructor_user`.

---

## 🛠️ Technology Stack
- **Backend & Production Server:** Python 3.12+ / Django 6.1.2 / Gunicorn 23.0.0
- **Database:** Supabase Managed PostgreSQL 17.11 (`psycopg3`, `dj-database-url`) with offline SQLite fallback for local dev/tests
- **Frontend & Visualizations:** Django Server-Side Templates, Tailwind CSS (Electric Crimson & Obsidian theme), Chart.js 4
- **Audio DSP:** Client-Side Web Audio API (Autocorrelation Tuner, Lookahead Metronome, Pluck Synthesis)
- **Static Delivery & Hosting:** WhiteNoise 6.9.0, Render Web Service (HTTPS)

---

## 💻 Local Setup & Automated Tests

```powershell
# 1. Clone & activate virtual environment
git clone https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7.git
cd FretMate-Dacumos-BrixelJay-G7
python -m venv venv
.\venv\Scripts\activate

# 2. Install dependencies & configure .env
pip install -r requirements.txt
Copy-Item .env.example .env

# 3. Migrate, seed data & verify automated tests (47 tests)
python manage.py migrate
python manage.py seed_data
python manage.py test

# 4. Run locally
python manage.py runserver
```

---

## 🌿 GitHub Branching Strategy
- `main`: Production deployment branch (auto-deploys to Render; no direct commits).
- `develop`: Integration branch.
- Work branches (`feature/*`, `fix/*`, `hardening/*`, `test/*`, `deploy/*`, `docs/*`) are branched from `develop`, merged via Pull Requests into `develop`, then released via Pull Request into `main` (all merged branches preserved).

| Phase | Key Branches & Pull Requests |
| :--- | :--- |
| **PD2** | `feature/practice-session-crud`, `feature/pd2-test-accounts-and-docs` (PR #1/#2), `feature/pd2-completion-report-final` (PR #3), Release PR #4. |
| **PD3** | `fix/iss-02-guest-cleanup-and-config` (PR #5), `hardening/validation-and-data-integrity` (PR #6), `hardening/access-control-and-security` (PR #7), `test/pd3-hardening-tests` (PR #8), `docs/pd3-hardening-report` (PR #9), Release PR #10. |
| **PD4** | `deploy/production-settings` (PR #11 → `develop`, PR #12 → `main`), `deploy/final-srs-and-docs` (PR #13 → `develop`, PR #14 → `main`), `feature/live-landing-and-profile-polish` (PR #15 → `develop`, PR #16 → `main`). |

---

## 📂 Project Structure
```text
FretMate/
├── dashboard/                     # Core app: models, views, forms, error_views, management commands, 47 tests
├── docs/
│   ├── FretMate-Dacumos-BrixelJay-G7-SRS.pdf  # Final SRS/SDD PDF (PD4)
│   ├── FretMate-Dacumos-BrixelJay-G7-PD3.pdf  # PD3 Hardening Report PDF
│   ├── FretMate-Dacumos-BrixelJay-G7-PD2.pdf  # PD2 Completion Report PDF
│   ├── PD3_Report.md
│   └── PD2_Report.md
├── fretmate_project/              # Django settings (Render + Supabase + WhiteNoise + HTTPS), URLs, WSGI
├── templates/                     # Responsive templates + custom 404.html, 500.html, 403.html
├── static/                        # Custom logo.svg, studio_bg.jpg, tuner.js, metronome.js
├── build.sh                       # Render build script (pip, collectstatic, migrate, seed_data)
├── render.yaml                    # Render Blueprint configuration
├── .python-version                # Pinned Python 3.12.8 runtime for Render
├── requirements.txt               # Locked production dependencies
└── README.md                      # Project & deployment documentation
```

---

## 📜 PD4 Submission Details
- **Live Deployment Link:** https://fretmateim.onrender.com
- **GitHub Repository:** https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7
- **Final SRS Document:** `docs/FretMate-Dacumos-BrixelJay-G7-SRS.pdf`
- **PD4 Submission Form:** https://forms.gle/ojY9HUsibAmR9fp29
