# 03 — Implementation Plan & Roadmap

> **v2 Direction Update:** LearnOS is pivoting from an Admin-curated CMS to a **Student-Driven Automated Learning Path Engine** (Domain → Subtopics → Interactive Preview → Automated Scraping & Synthesis → Cron Freshness). See **[05 — Automated Learning Path Architecture](file:///Users/abhishekratnakar/LearnOS/docs/05-automated-learning-path-architecture.md)** for the current local goals, future production goals, and external DB/`pgvector` strategy.

## 1. Incremental Build Strategy (v1 Foundation — Completed)

LearnOS will be built in **5 sequential phases**. After each phase, the application is run, tested, and verified end-to-end before moving to the next phase.

---

### Phase 1: Foundation & Authentication
**Goal:** Working full-stack skeleton with PostgreSQL, migrations, and secure cookie-based auth.

- **Deliverables:**
  - Repository structure under `learnos/` (`backend/`, `frontend/`, `docker-compose.yml`, `.env.example`).
  - PostgreSQL 16 service + FastAPI app with `/api/health`.
  - SQLAlchemy 2.x async engine + Alembic initial migration for all 17 core tables.
  - Auth endpoints (`/register`, `/login`, `/logout`, `/me`, `/preferences`) with Argon2 hashing and HTTP-only JWT cookies.
  - Next.js App Router shell, `/api/*` rewrite proxy, Tailwind v3 theme (light/dark), collapsible sidebar layout, `/login`, `/register`, and route protection.
- **Verification Gate:** Register, login, refresh page (session persists via HTTP-only cookie), logout, and verify unauthorized requests to protected endpoints return `401`.

---

### Phase 2: Curriculum & Admin CMS
**Goal:** Dynamic, database-driven curriculum with full Admin management and seed data.

- **Deliverables:**
  - Backend CRUD + RBAC (`require_admin`) for Subjects, Modules, Topics, Topic Prerequisites (with DFS cycle detection), Lessons, Lesson Sections (with reordering), and Lesson Resources.
  - Idempotent seed script creating:
    - The 11 initial categories (`DL`, `OS`, `CV`, `Computer Architecture`, `GenAI`, `GO`, `Backend`, `Frontend - React`, `HLD`, `System Design`, `DS`).
    - One clearly labelled sample curriculum (`Machine Learning → Supervised Learning → Regression → Linear Regression`) with rich sections (Markdown, KaTeX math, Python code) and sample questions.
    - One default Admin and one demo Student account (for local dev only).
  - Admin UI pages: `/admin`, `/admin/subjects`, `/admin/topics`, `/admin/lessons`, with structured section editors and publish toggles.
- **Verification Gate:** Admin creates a subject → module → topic → lesson → publishes it; Student sees it via API and cannot access `/admin` mutations (`403`).

---

### Phase 3: Core Learning Experience
**Goal:** Complete dual-mode learning flow, rich lesson rendering, bookmarks, and progress tracking.

- **Deliverables:**
  - `/dashboard` with student stats, Continue Learning, Weak Areas, Bookmarks, and rule-based **Today's Learning**.
  - `/subjects` explorer with category/difficulty filters and progress bars.
  - `/subjects/[subjectSlug]` and `/subjects/[subjectSlug]/topics/[topicSlug]` curriculum explorer showing prerequisites and topic statuses.
  - `/learn/[lessonId]` Dual-Mode Lesson Viewer:
    - **Learn from Scratch** vs. **Revision** mode layout switching.
    - Markdown + KaTeX math rendering + sanitized HTML.
    - Monaco Editor (read-only, dynamic import) with copy-to-clipboard for code sections.
    - Previous/Next topic navigation, Bookmark toggle, Mark as Completed, and `study_sessions` tracking.
  - `/bookmarks` and `/profile` (including learning mode switcher).
- **Verification Gate:** Student switches between *Learn from Scratch* and *Revision* modes on the same lesson without losing progress; math and code render cleanly.

---

### Phase 4: Practice, Assessments & Analytics
**Goal:** Practice engine, timed assessments, honest mastery scoring, and analytics.

- **Deliverables:**
  - Admin CMS pages: `/admin/questions` and `/admin/assessments`.
  - `/practice` & `/practice/[topicId]`: MCQ practice with difficulty filter, instant answer checking, explanation reveal, question bookmarking, and attempt history.
  - `/assessments`, `/assessments/[assessmentId]`, `/assessments/[assessmentId]/result`: timed assessment runner, question navigator, server-side grading, and result breakdown.
  - `/progress`: subject & topic analytics, mastery scores, and `Needs Revision` status triggers.
  - Backend `mastery_service`: transparent scoring rules combining practice accuracy and assessment scores.
- **Verification Gate:** Inspect network responses for `GET /questions` and `GET /assessments/{id}` to confirm `is_correct` is never exposed before submission; verify `Needs Revision` and `Completed` states update accurately.

---

### Phase 5: Testing & Hardening
**Goal:** Automated test coverage and end-to-end acceptance verification.

- **Deliverables:**
  - Pytest suite (`backend/tests/`) covering:
    - Registration, login, logout, cookie auth
    - RBAC (student blocked from admin routes; student isolated from other students' data)
    - Curriculum CRUD & prerequisite cycle rejection
    - Zero answer leakage before submission
    - Practice & assessment grading + progress persistence
  - Frontend smoke/flow verification for key student and admin journeys.
  - Finalized `README.md` setup instructions.

---

## 2. Architectural Risks & Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Circular Topic Prerequisites** | Infinite loops in curriculum/recommendation logic | Enforce DFS cycle detection in `topic_service` before saving any prerequisite edge. |
| **Cross-Origin Cookie Issues** | Auth fails between `localhost:3000` and `localhost:8000` | Route `/api/*` through Next.js `rewrites` so cookies remain same-origin. |
| **XSS via Lesson Markdown** | Script injection in lesson content | Sanitize rendered HTML with `rehype-sanitize` configured with an explicit allowlist for KaTeX classes. |
| **Monaco Bundle Bloat / SSR Crash** | Slow page loads or Next.js SSR errors | Load `@monaco-editor/react` via `next/dynamic(..., { ssr: false })` only on lesson/code views. |
| **Answer Leakage in API** | Students inspecting network tab see MCQ answers | Use separate Pydantic schemas: `QuestionOut` (no `is_correct`) vs. `QuestionReviewOut` (post-submission only). |

---

## 3. Acceptance Criteria

### Student Journey (End-to-End)
1. Student registers, logs in, and selects *Learn from Scratch* or *Revision* mode.
2. Opens a subject, explores modules/topics, and opens a topic lesson.
3. Reads theory, math formulas (KaTeX), and code examples (Monaco).
4. Bookmarks a topic and marks the lesson complete.
5. Attempts topic practice questions and views explanations.
6. Completes a timed topic assessment and views the result summary.
7. Sees updated progress, mastery score, and Today's Learning recommendations.
8. Logs out, logs back in, and resumes with all progress intact.

### Admin Journey (End-to-End)
1. Admin logs in and accesses `/admin`.
2. Creates a subject, adds modules, adds topics, and sets prerequisites.
3. Creates a lesson with ordered sections (including code & math) and external resource links.
4. Adds practice MCQs and builds an assessment.
5. Publishes the content and verifies a student can access and complete it.

