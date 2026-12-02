# Project Development 3 — Hardening Report

## Project Information

| Field | Details |
| :--- | :--- |
| **System Name** | FretMate |
| **Student Name** | Dacumos, Brixel Jay |
| **Section** | G7 |
| **Increment** | Project Development 3 – Hardening of Core Features |
| **Core Feature Hardened** | Guitar Practice Session Logging & Skill Management (Practice Logger) |
| **GitHub Repository** | [https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7) |
| **Date Submitted** | 12/02/2026 |
| **Official PDF** | [`docs/FretMate-Dacumos-BrixelJay-G7-PD3.pdf`](FretMate-Dacumos-BrixelJay-G7-PD3.pdf) |

---

## 1. PD2 Issues Resolved

| PD2 Issue ID | Description | Fix Applied | Status | PR Link |
| :--- | :--- | :--- | :---: | :--- |
| `ISS-01` | Local development falls back to SQLite when `DATABASE_URL` is left empty in `.env`. | Hardened `fretmate_project/settings.py` and `.env.example` so `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, cookie flags, and Supabase Transaction Pooler options (`DISABLE_SERVER_SIDE_CURSORS=True`, `CONN_MAX_AGE=0`, `prepare_threshold=None`, SSL) are controlled cleanly from `.env`. SQLite fallback remains intentional for offline development and isolated test runs. | Fixed (Hardened) | [PR #5](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/5) |
| `ISS-02` | Abandoned Guest accounts remain in `auth_user` if a guest closes the tab without clicking Exit Guest or Register Free. | Hardened `dashboard/management/commands/cleanup_guests.py` (`--days` default 7, `--dry-run`, `last_login` check, staff/superuser guard, `transaction.atomic()`), and updated POST-only `logout_view` in `dashboard/views.py` to purge temporary `guest_*` users upon sign out. | Fixed | [PR #5](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/5), [PR #7](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/7) |

---

## 2. Hardening Checklist

### 2.1 Validation and Error Handling
| Item | Status | Evidence |
| :--- | :---: | :--- |
| Server-side validation on every core feature form (not only HTML required) | Done | `dashboard/forms_session.py` (`clean_duration_minutes`, `clean_focus_area`, `clean_notes`), `dashboard/forms.py`, `dashboard/forms_song.py`; verified by `test_core_logger_invalid_duration_rejected`. |
| Business rules enforced | Done | `PracticeSessionForm.clean()` enforces a 1,440-minute daily total cap across sessions; `SongForm` enforces case-insensitive unique `(title, artist)` and YouTube host validation; `RegistrationForm` blocks reserved `guest_` prefix. |
| Clear success and error messages for every action | Done | `templates/logger.html` (`showAlert()` + inline errors on `#loggerForm` & `#editSessionForm`); Django `messages` across auth, profile, songs, and `@role_required`. |
| Custom 404 and 500 error pages (no Django debug pages) | Done | `dashboard/error_views.py`, `fretmate_project/urls.py`, `templates/404.html`, `templates/500.html`, `templates/403.html`; verified by `test_custom_404_and_500_pages_rendered`. |
| Invalid URLs and IDs do not crash the system (`get_object_or_404`) | Done | `get_object_or_404` on `get_practice_session`, `update_practice_session`, `delete_practice_session`, `instructor_student_detail`, and `api_chord_progress`; verified by `test_invalid_session_id_returns_404`. |

### 2.2 Security and Access Control
| Item | Status | Evidence |
| :--- | :---: | :--- |
| Every core feature view requires login | Done | `@login_required` / `@role_required` on all logger, CSV, dashboard, profile, library, songs, tuner, and metronome views; verified by `test_core_feature_views_require_login`. |
| Role checks on every view, not only hidden buttons | Done | `@role_required([ROLE_GUITARIST])` on logger CRUD/CSV; `@role_required([ROLE_INSTRUCTOR])` on `dashboard_instructor` & `instructor_student_detail`; verified by `test_core_logger_routes_block_instructor_role`. |
| Users cannot open or edit another user's record by changing the ID in the URL | Done | `get_object_or_404(PracticeSession, id=session_id, user=request.user)` across read/update/delete; `instructor_student_detail` filters `profile__role=ROLE_GUITARIST`; verified by `test_cannot_access_or_modify_other_users_record`. |
| CSRF token on every POST form | Done | `{% csrf_token %}` on all POST forms & `X-CSRFToken` on AJAX fetch; verified by `test_csrf_enforced_on_post_forms`. |
| Data-changing actions (delete, update) use POST only, never GET | Done | `@require_POST` on `update_practice_session`, `delete_practice_session`, `logout_view`, `guest_login`, and `api_chord_progress`; verified by `test_mutating_endpoints_reject_get_requests`. |
| No raw SQL built from user input; no `\|safe` on user input | Done | Django ORM only; all `\|safe` tags replaced with `json_script`; DOM cards in `logger.html` use `textContent`; CSV export escapes formula prefixes. |
| Secrets in `.env` only; `DEBUG` controlled by `.env` | Done | `settings.py` reads `DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `DATABASE_URL` from `.env`; `.env` and `db.sqlite3` excluded in `.gitignore`. |

### 2.3 Data Integrity and Database
| Item | Status | Evidence |
| :--- | :---: | :--- |
| Model constraints set (`unique`, `null`/`blank`, `choices`, validators) | Done | `dashboard/models.py` & `0005_pd3_hardening_constraints.py` (`CheckConstraint`s, case-insensitive `UniqueConstraint` on `Tab`, `UniqueConstraint` on `UserChordProgress`). |
| Correct `on_delete` behavior for every ForeignKey | Done | `CASCADE` for user-owned records; `PROTECT` on `UserChordProgress.chord`. |
| Multi-step saves wrapped in `transaction.atomic()` | Done | `views.register`, `RegistrationForm.save`, `UserProfileUpdateForm.save`, `SongForm.save`, logger CRUD, and `cleanup_guests`. |
| Duplicate form submissions prevented (redirect after POST) | Done | PRG redirects on non-AJAX `logger`, `register`, `profile_view`, and `songs`; verified by `test_core_logger_non_ajax_post_redirects_prg`. |
| List pages use `select_related` / `prefetch_related` where needed | Done | `select_related` / `prefetch_related` across dashboards, logger, library, songs, and student detail views. |
| Delete actions ask for confirmation | Done | `#deleteSessionModal` in `templates/logger.html` requires explicit confirmation before `POST /logger/<id>/delete/`. |

---

## 3. Automated Tests
- **Test file location:** `dashboard/tests.py`
- **Test run result:** `Ran 43 tests in 39.493s — OK` (`python manage.py test`)

---

## 4. Branches and Pull Requests

| Branch | Merged Into | Pull Request | What it contains |
| :--- | :--- | :--- | :--- |
| `fix/iss-02-guest-cleanup-and-config` | `develop` | [PR #5](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/5) | PD2 ISS-01/ISS-02 fixes, `.env`/Supabase pooler hardening, custom 404/500/403 pages. |
| `hardening/validation-and-data-integrity` | `develop` | [PR #6](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/6) | Server-side validation, 1,440m daily cap, DB constraints, `PROTECT`, `transaction.atomic()`, XSS-safe logger JS. |
| `hardening/access-control-and-security` | `develop` | [PR #7](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/7) | View-level `@role_required`, POST-only logout + guest cleanup, PRG, CSV sanitization, `json_script`. |
| `test/pd3-hardening-tests` | `develop` | [PR #8](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/8) | 21 automated PD3 hardening tests (43 total passing) and README test guide. |
| `docs/pd3-hardening-report` | `develop` | [PR #9](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/9) | PD3 Hardening Report markdown summary and initial PDF committed to `docs/`. |
| `docs/pd3-official-template-pdf` | `develop` | [Compare / PR](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/compare/develop...docs/pd3-official-template-pdf) | Regenerated `docs/FretMate-Dacumos-BrixelJay-G7-PD3.pdf` using the exact official PD3 report template. |
| `develop` | `main` | [PR #10](https://github.com/biji929/FretMate-Dacumos-BrixelJay-G7/pull/10) | Project Development 3 Hardening increment release merged into `main`. |

---

## 5. Evidence Screenshots
Live screenshots demonstrating the server-side validation error (`/logger/`), blocked unauthorized role URL (`/dashboard/instructor/`), and custom `404` page (`DEBUG=False`) are embedded in [`docs/FretMate-Dacumos-BrixelJay-G7-PD3.pdf`](FretMate-Dacumos-BrixelJay-G7-PD3.pdf).

---

## 6. Remaining Tasks

| No. | Task | Description | Priority | Target Increment |
| :--- | :--- | :--- | :---: | :--- |
| 1 | **Instructor Session Feedback** | Allow instructors to leave timestamped coaching notes on individual student practice logs. | High | Project Development 4 |
| 2 | **Practice History Filtering & Search** | Add date-range, focus-area filter, and keyword search controls to `/logger/`. | Medium | Project Development 4 |
| 3 | **Practice Streak Reminders** | Optional in-app and email goal milestone alerts when approaching weekly targets. | Low | Project Development 4 |

---

## 7. Outstanding Issues

| Issue ID | Description | Steps to Reproduce | Severity | Status / Workaround |
| :--- | :--- | :--- | :---: | :--- |
| `ISS-03` | Remote Supabase PostgreSQL schema requires running `migrate` after pulling PD3 hardening migration `0005`. | 1. Pull `main` on a machine with `DATABASE_URL` pointing to Supabase. 2. Run `runserver` without running `migrate`. | Minor | Expected deployment step: run `python manage.py migrate` once on each environment connected to Supabase. |

---

## 8. Test Accounts

| Role | Username / Email | Password |
| :--- | :--- | :--- |
| **Instructor** | `instructor_user` / `instructor@fretmate.test` | `Testpass123!` |
| **Student (Guitarist)** | `guitarist_user` / `guitarist@fretmate.test` | `Testpass123!` |
| **Guest Explorer** | Click **Continue as Guest** on `/login/` or `/` | None (One-Click POST) |

---

## 9. Declaration

I declare that the work described in this report is my own, that it is accurately reflected in my GitHub repository, and that all remaining tasks and known issues are disclosed above.

**Name:** Brixel Jay Dacumos  
**Date:** 12/02/2026
