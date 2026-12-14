# LearnOS — AI-Ready Personalized Learning and Revision Platform

**LearnOS** is a centralized, personalized learning and revision platform designed for college students, self-learners, and software engineers. It organizes technical knowledge into a **single unified curriculum**—combining structured theory, mathematical foundations, practical code implementations, practice questions, assessments, and progress analytics—while adapting the learning experience to the user's selected mode.

> **Status:** v1 Implemented (Backend + Frontend + Docker Compose Ready)

---

## Why LearnOS?

Most platforms fall into one of two extremes:
- **Generic LMS / Course Platforms** force linear video/lesson consumption with no structured revision path.
- **Note-taking apps** store static text without practice, diagnostics, mastery tracking, or prerequisite structure.

LearnOS bridges this gap by separating **what you learn** (one unified curriculum) from **how you learn it** (Beginner vs. Revision mode).

---

## Core Product Principle: One Curriculum, Two Modes

There are **no separate beginner and revision databases**. Both modes read the exact same `Subject → Module → Topic → Lesson` hierarchy:

1. **Learn from Scratch Mode** (For Beginners)
   - Checks prerequisites before starting.
   - Presents step-by-step theory, intuitive examples, mathematical foundations, visualizations, and practical code.
   - Concludes with practice questions, topic assessment, and next-topic recommendations.

2. **Revise What I Know Mode** (For Revision Students)
   - Allows direct jumping to any subject or topic.
   - Leads with concise topic summaries, key definitions, important formulas, common mistakes, and interview-relevant points.
   - Offers quick diagnostic questions to pinpoint weak concepts and recommend targeted revision.
   - Keeps full theory accessible on demand—learners remain in control and can switch modes anytime without losing progress.

---

## Key Modules (v1 Scope)

| Module | Capabilities |
| :--- | :--- |
| **1. Authentication & Profiles** | Registration, login, logout, Argon2 password hashing, HTTP-only cookie sessions, Student & Admin roles, learning mode preferences. |
| **2. Dashboard & Today's Learning** | Learning streak, completed/in-progress topics, practice accuracy, weak areas, bookmarks, continue learning, and rule-based daily recommendations. |
| **3. Subject Explorer** | Browse subjects by category, difficulty, estimated time, and progress. Admins can add subjects without code changes. |
| **4. Topic & Curriculum Explorer** | Hierarchical curriculum view with topic prerequisites (DAG), difficulty, status (`Not Started`, `In Progress`, `Needs Revision`, `Completed`), and lesson/question counts. |
| **5. Learning Mode Selection** | Seamless switching between *Learn from Scratch* and *Revise What I Know* during onboarding and from the workspace header/profile. |
| **6. Structured Lesson Viewer** | Modular sections (Intro, Objectives, Prerequisites, Theory, Math via KaTeX, Code via Monaco, Examples, Mistakes, Summary, Resources), auto-progress, bookmarks, prev/next navigation. |
| **7. Topic-Wise Practice** | MCQs by difficulty, instant feedback + explanations after submission, bookmarking, and attempt history. |
| **8. Basic Assessments** | Timed/untimed topic assessments using the question bank, question navigation, result breakdown, and attempt history. |
| **9. Learning Analytics** | Transparent progress & mastery tracking separating lesson completion from practice/assessment mastery. |
| **10. Admin CMS** | Full CRUD for subjects, modules, topics, prerequisites, structured lesson sections, external resource links, questions, assessments, and publish controls. |

---

## Technology Stack

### Frontend
- **Framework:** Next.js (App Router) + TypeScript
- **Styling & Icons:** Tailwind CSS v3, Lucide React
- **Forms & Validation:** React Hook Form + Zod
- **Rich Content:** `react-markdown` + `remark-math` + `rehype-katex` + `rehype-sanitize` (KaTeX math), Monaco Editor (read-only code examples)

### Backend
- **Framework:** FastAPI (Python)
- **Validation:** Pydantic v2
- **ORM & Migrations:** SQLAlchemy 2.x (async) + Alembic
- **Database:** PostgreSQL 16

### DevOps & Tooling
- Docker & Docker Compose
- Environment-based configuration (`.env`)
- Pytest + HTTPX (backend testing)

---

## Initial Curriculum Structure

LearnOS starts with categories matching the existing study workspace folders (preserving original labels without fabricating notes):

- `DL`
- `OS`
- `CV`
- `Computer Architecture`
- `GenAI`
- `GO`
- `Backend`
- `Frontend - React`
- `HLD`
- `System Design`
- `DS`

A clearly labelled **sample demonstration curriculum** (`Machine Learning → Supervised Learning → Regression → Linear Regression`) will be included via seed data to demonstrate the full end-to-end workflow.

---

## Planned Repository Structure

```text
LearnOS/
├── (existing college study folders preserved at root)
├── README.md
├── docs/
│   ├── 01-product-vision-and-requirements.md
│   ├── 02-architecture-and-database.md
│   └── 03-implementation-plan.md
└── learnos/                    # Application codebase (to be built in Phases 1-5)
    ├── docker-compose.yml
    ├── .env.example
    ├── backend/
    │   ├── app/
    │   │   ├── api/            # Modular FastAPI routers
    │   │   ├── core/           # Config, security, dependencies, logging
    │   │   ├── models/         # SQLAlchemy 2.x models
    │   │   ├── schemas/        # Pydantic v2 schemas
    │   │   ├── services/       # Business logic (mastery, recommendations, grading)
    │   │   ├── repositories/   # Data access layer
    │   │   └── main.py
    │   ├── migrations/         # Alembic migrations
    │   └── tests/              # Pytest suite
    └── frontend/
        ├── app/                # Next.js App Router pages
        ├── components/         # Shared UI, LessonRenderer, MathBlock, MonacoCodeBlock
        ├── features/           # Domain-specific modules
        ├── hooks/              # Custom React hooks
        ├── lib/                # API client, Zod schemas, auth utilities
        └── types/              # TypeScript interfaces
```

---

## Documentation Index

Detailed specifications and implementation blueprints are in [`docs/`](file:///Users/abhishekratnakar/LearnOS/docs):

1. **[Product Vision & Requirements](file:///Users/abhishekratnakar/LearnOS/docs/01-product-vision-and-requirements.md)** — Target users, dual-mode UX, detailed module requirements, CMS specs, and v1 boundaries.
2. **[Architecture & Database Design](file:///Users/abhishekratnakar/LearnOS/docs/02-architecture-and-database.md)** — System architecture, unified curriculum model, complete 17-table PostgreSQL schema, API endpoints, security rules, and future AI/automation extension points.
3. **[Implementation Plan & Roadmap](file:///Users/abhishekratnakar/LearnOS/docs/03-implementation-plan.md)** — Phased build plan (Phases 1–5), risk mitigations, testing strategy, and acceptance criteria.
4. **[Hybrid Enrichment & Grounded AI Practice](file:///Users/abhishekratnakar/LearnOS/docs/04-hybrid-enrichment-and-ai-practice.md)** — Admin-triggered MDN/GitHub/Tavily/YouTube retrieval, Mermaid diagrams, Draft→Publish workflow, and grounded LLM MCQ/Theory practice.
5. **[Automated Learning Path Architecture (v2)](file:///Users/abhishekratnakar/LearnOS/docs/05-automated-learning-path-architecture.md)** — Student-only Domain → Subtopic → Preview → Auto-Build flow, APScheduler cron jobs, external PostgreSQL + `pgvector` strategy, and current vs. future goals.
6. **[Cloud Deployment & Local `.venv` Guide](file:///Users/abhishekratnakar/LearnOS/docs/06-cloud-deployment-and-local-venv.md)** — Running locally without Docker via `.venv`, plus Oracle Cloud, GCP, and Vercel/Neon/Railway hosting options.

---

## Implementation Roadmap Summary

1. **Phase 1 — Foundation:** Project scaffolding, Docker Compose, PostgreSQL + Alembic, Authentication & RBAC, Next.js shell.
2. **Phase 2 — Curriculum & CMS:** Subjects, Modules, Topics, Prerequisites (DAG), Lessons, Sections, Resources, Admin CMS, Seed Data.
3. **Phase 3 — Learning Experience:** Dashboard, Today's Learning, Subject/Topic Explorers, Dual-Mode Lesson Viewer (KaTeX + Monaco), Bookmarks, Progress.
4. **Phase 4 — Practice & Assessments:** Question Bank, Practice Engine, Timed Assessments, Results & History, Learning Analytics.
5. **Phase 5 — Verification & Hardening:** Automated backend/frontend tests, security verification, end-to-end acceptance checks.

---

## Running Locally (Start / Stop)

All Docker Compose commands should be run from the `learnos/` directory:

```bash
cd learnos
```

### First-Time Setup
```bash
cp .env.example .env
docker compose up -d --build
```

### Daily Start & Stop
- **Start (background):**
  ```bash
  docker compose up -d
  ```
- **Start after code or dependency changes (rebuild):**
  ```bash
  docker compose up -d --build
  ```
- **View logs:**
  ```bash
  docker compose logs -f
  ```
- **Stop containers (keeps database data):**
  ```bash
  docker compose down
  ```
- **Pause / resume without removing containers:**
  ```bash
  docker compose stop
  docker compose start
  ```
- **Reset database (clean slate + re-seed):**
  ```bash
  docker compose down -v
  docker compose up -d --build
  ```

### Local URLs & Demo Student Account
- **Frontend:** `http://localhost:3000`
- **Backend API Docs:** `http://localhost:8000/api/docs`
- **Student:** `student@learnos.dev` / `Student123!` *(bypassed automatically when `AUTH_DISABLED=true` in `.env`)*

### Running Without Docker (`.venv` + Local PostgreSQL)
1. **Create local Postgres user & DB (one-time):**
   ```bash
   psql postgres -c "CREATE USER learnos WITH PASSWORD 'learnos_dev_password';"
   psql postgres -c "CREATE DATABASE learnos OWNER learnos;"
   ```
2. **Terminal 1 (Backend):**
   ```bash
   cd learnos/backend
   set -a && source ../.env && set +a
   .venv/bin/python -m app.seed
   .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
3. **Terminal 2 (Frontend):**
   ```bash
   cd learnos/frontend
   npm run dev
   ```

