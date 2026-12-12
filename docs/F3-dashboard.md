# R3 / F3 — Role-based dashboards

Each role gets its own dashboard and the backend only lets a user open their own
role's dashboard (`require_student`, `require_teacher`, `require_parent`, `require_admin`).

| Role | What the dashboard shows |
|------|--------------------------|
| Student | Stats, **best-matching teacher offers with a match score**, save/unsave offers, fee insights (what tutors charge vs. your budget), recent requests, getting-started checklist, link up to 2 parents, activity timeline |
| Teacher | Stats, get-verified banner, **best-matching student requests**, verification status (approved / pending / rejected with reason), subject demand (last 30 days), student budgets for your subjects, saved requests, checklist, activity |
| Parent | Each linked child (tabs if more than one): profile, subjects, request count, top matching tutors, recent requests |
| Admin | Platform totals, approval rate, **posts per week** and **sign-ups per week** charts (hover + table view), users by role, top subjects, verification queue, newest members |

Features planned in the SRS but not built yet (classes, homework, payments, earnings,
reports…) are shown as greyed-out "Soon" items so the dashboard is ready for them.

## MVC files

| Layer | Files |
|-------|-------|
| Model | `models/saved_post.py` (new `saved_posts` collection), `models/dashboard_queries.py` (read-only counts and groupings), `models/parent_link.py` |
| Controller | `routes/dashboard_routes.py`, `controllers/dashboard_controller.py`, `services/dashboard_service.py`, `services/match_service.py` |
| View | `pages/*DashboardPage.jsx`, `components/dashboard/*`, `styles/dashboard.css` |

## API (all need `Authorization: Bearer <token>`)

| Method | Path | Who |
|--------|------|-----|
| GET | `/api/dashboard/student` · `/teacher` · `/parent` · `/admin` | that role only |
| POST / DELETE | `/api/dashboard/student/parents` · `/student/parents/{parent_id}` | student |
| GET | `/api/dashboard/saved` | student, teacher |
| POST / DELETE | `/api/dashboard/saved/{post_id}` | student (offers), teacher (requests) |

## Match score (out of 100) — `services/match_service.py`

Same subject 40 · same class level 20 · shared days up to 20 · time slot fits 10 (or "Flexible") ·
fee within budget 10 (or 5 if at most 20% over).

## Run, seed and test (from `backend/`)

```
python -m uvicorn app.main:app --reload --port 8001     # backend (frontend expects port 8001)
python -m scripts.seed_demo                              # demo accounts + posts (…demo@example.com)
python -m scripts.seed_demo --remove                     # delete the demo data
python -m unittest discover tests -v                     # 16 tests, uses the tutornest_test database
```

The demo password is written at the top of `scripts/seed_demo.py`. Without SMTP settings in
`.env`, the login OTP is printed in the backend terminal.
