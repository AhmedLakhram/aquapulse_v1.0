# EcoAlert TN 🌍⚡💧

**Real-time tracking of electricity (STEG) and water (SONEDE) outages in Tunisia — for citizens and field agents.**

[![Status](https://img.shields.io/badge/status-live_beta-2ea44f)](https://ecoalert-tn.onrender.com)
[![Hackathon](https://img.shields.io/badge/🏆_1st_place-Green_IT_Hackathon-F5A300)](#-awards)
[![Backend](https://img.shields.io/badge/backend-Python_·_FastAPI-3776AB)](#-tech-stack)
[![Mobile](https://img.shields.io/badge/mobile-Flutter-02569B)](#-tech-stack)
[![DB](https://img.shields.io/badge/data-PostgreSQL_·_PostGIS-336791)](#-tech-stack)
[![License](https://img.shields.io/badge/license-Proprietary_(rights_reserved)-lightgrey)](LICENSE)

During a power or water cut, nobody really knows **where** it is, **why**, or **until when**. EcoAlert TN brings citizens and the responsible operators onto a single, bilingual (🇫🇷 / 🇹🇳 FR–AR) platform — a **website** and an **Android app** sharing one API — so an outage is reported once, verified by the operator, and followed live by everyone affected.

> 🔗 **Live demo:** https://ecoalert-tn.onrender.com
> ⏳ It runs on free hosting, so the **first load may take ~30–60s to wake up** — thanks for your patience.

---

## 📸 Screenshots

| National map (web) | Green Impact (web) |
|---|---|
| ![Map](docs/screenshots/02-map.jpg) | ![Green Impact](docs/screenshots/03-green-impact.jpg) |

| Home (web) | Android app — map | Android app — account |
|---|---|---|
| ![Home](docs/screenshots/01-home.jpg) | ![App map](docs/screenshots/04-app-map.jpg) | ![App account](docs/screenshots/05-app-account.jpg) |

---

## ✨ Features

**For citizens**
- Report an outage with **GPS location + photo** (type: power cut, water cut, or leak).
- **"Me too"** confirms an existing incident instead of creating a duplicate.
- Follow your reports step by step, with **live notifications**.
- National map, scheduled interruptions, and a daily risk index.
- **Privacy by design:** a citizen's exact position is **never public** — it is blurred to ~500 m; only authorized agents see the exact point.

**For STEG / SONEDE agents**
- Verify, accept or reject reports (a rejection requires a reason).
- Plan interventions (team, lead, expected end time, report).
- Reply to affected citizens (internal or public messages) and attach proof photos.
- **Scoped access:** each agent only sees and edits their own network and governorates.
- **Anomaly detection** (unusual spikes, repeated faults, clusters, high rejection rate) — explainable, rule-based.

**For the administrator**
- Validate agent accounts and set their perimeter, manage users, audit log.
- Manage the private Android beta (testers, versions, signed links).

**EcoAlert AI & Green Impact**
- A transparent, rule-based **risk index** (weather + live incidents) — explained factor by factor, never presented as a probability or a real event.
- A **Green Impact** page with **real measurements only** (repaired leaks, resolution time…) — what cannot be measured is shown as such, no greenwashing.

---

## 🧱 Tech stack

| Layer | Tech |
|---|---|
| **API / server** | Python, **FastAPI**, SQLAlchemy 2, Alembic migrations |
| **Database** | **SQLite** (local dev) → **PostgreSQL + PostGIS** (production) |
| **Website** | Plain **HTML / CSS / JavaScript** (no build step), **Leaflet** maps, bilingual FR/AR with RTL |
| **Mobile** | **Flutter** (Android), same API as the website |
| **Realtime** | WebSocket (authenticated per message, filtered by audience) |
| **Security** | Argon2 password hashing, short-lived JWT + rotating refresh tokens, TOTP 2FA, DB-backed rate limiting, audit log |
| **Media** | Images re-encoded to **WebP**, EXIF/GPS metadata stripped |
| **Hosting** | Render (API) · Supabase (PostgreSQL/PostGIS + private storage) · Brevo (SMTP) |

**Quality:** ~168 backend tests (pytest) + 19 app tests (Flutter), run on every change.

---

## 🗺️ Architecture

```
  Website (HTML/JS)  ─┐
                      ├─►  API (FastAPI)  ─►  PostgreSQL + PostGIS   (Supabase)
  Android app (Flutter)┘        │          ─►  Private file storage   (Supabase)
                                └─────────  ─►  Email (Brevo SMTP)
```

The website and the app never talk to the database directly — the **API** holds the business rules, the workflow state machine, and all security checks.

---

## 📂 Project structure

```
backend/    FastAPI app, SQLAlchemy models, Alembic migrations, tests
frontend/   Static website (HTML/CSS/JS), bilingual FR/AR
mobile/     Flutter Android app (citizen + agent + admin)
infra/      Docker Compose (PostgreSQL 17 + PostGIS 3.5) for local testing
docs/       Specification, plan, deployment guide
render.yaml Deployment blueprint
```

---

## 🚀 Run locally

```bash
# Backend
cd backend
python -m venv .venv && .venv/Scripts/activate   # Windows (or source .venv/bin/activate)
pip install -r requirements.txt
python -m pytest                                  # run the tests
uvicorn app.main:app --reload --env-file .env     # http://127.0.0.1:8000  ·  API docs: /docs

# Mobile (Flutter)
cd mobile
flutter pub get && flutter test
flutter run
```

Optional PostgreSQL + PostGIS for local testing: `cd infra && docker compose up -d`.

---

## 🏆 Awards

**🥇 1st place — Green IT Hackathon, Université de Gabès (Médenine), November 2026.**

---

## 📜 License & credits

This project is **source-available but not open source**: all rights reserved — see [LICENSE](LICENSE). You may read the code; using, deploying or reusing it requires written permission.

Third-party data & tools keep their own licenses:
- Administrative boundaries (24 governorates, 264 delegations): **geoBoundaries**, derived from **OpenStreetMap** — © OpenStreetMap contributors, **ODbL**.
- Weather: **Open-Meteo**. Map tiles: **OpenStreetMap**.
- STEG, SONEDE and other organizations are shown as **potential partners only** — no official partnership exists to date.

---

## 👤 Author

**Ahmed Lakhram** — Research MSc student in Embedded Systems & Telecommunications.
📧 ahmedlakhram@gmail.com · 💼 [linkedin.com/in/ahmedlakhram](https://www.linkedin.com/in/ahmedlakhram/)

For licensing or partnership inquiries, please get in touch.
