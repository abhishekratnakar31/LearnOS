# 02 — System Architecture & Database Design

## 1. High-Level Architecture

LearnOS follows a clean, decoupled **Client–Server Architecture**:

```text
┌──────────────────────────────────────────────────────────┐
│                Next.js Frontend (App Router)             │
│  TypeScript · Tailwind v3 · React Hook Form · Zod        │
│  KaTeX (Math) · Monaco Editor (Code) · Lucide Icons      │
└───────────────────────────┬──────────────────────────────┘
                            │ Same-origin /api/* proxy
                            ▼
┌──────────────────────────────────────────────────────────┐
│                 FastAPI Backend (Python)                 │
│  Routers (API) → Services (Logic) → Repositories (DB)    │
│  Pydantic v2 · Argon2 + HTTP-only JWT · SQLAlchemy 2.x   │
└───────────────────────────┬──────────────────────────────┘
                            │ asyncpg
                            ▼
┌──────────────────────────────────────────────────────────┐
│                  PostgreSQL 16 Database                  │
│             Managed via Alembic Migrations               │
└──────────────────────────────────────────────────────────┘
```

### Key Architectural Choices
1. **Same-Origin API Proxy:** Next.js `rewrites` route `/api/*` to the FastAPI backend. This eliminates cross-origin cookie issues (`localhost:3000` ↔ `localhost:8000`) and allows `HttpOnly`, `SameSite=Lax` cookies to work seamlessly in both local development and production.
2. **Layered Backend:**
   - `api/`: HTTP routing, request parsing, dependency injection (`get_current_user`, `require_admin`), response serialization.
   - `services/`: Business rules (DAG cycle detection for prerequisites, mastery calculation, rule-based Today's Learning recommendations, assessment grading).
   - `repositories/`: Pure SQLAlchemy 2.x async database queries.
   - `models/` & `schemas/`: Strict separation between ORM models and Pydantic API contracts.
3. **Safe Content Rendering:** Lesson Markdown is parsed with `react-markdown`, `remark-gfm`, `remark-math`, and `rehype-katex`, then sanitized via `rehype-sanitize` to prevent XSS. Code blocks render via dynamically imported `@monaco-editor/react` (`ssr: false`).

---

## 2. Database Schema (PostgreSQL + SQLAlchemy 2.x)

All tables use explicit primary keys, foreign keys with appropriate `ON DELETE` cascades, unique constraints, indexes on lookup columns, and UTC timestamps.

### Identity & Preferences
- **`users`**: `id`, `name`, `email` (unique, indexed), `password_hash`, `role` (`student` | `admin`), `preferred_learning_mode` (`scratch` | `revision`), `created_at`, `updated_at`.

### Unified Curriculum Hierarchy
- **`subjects`**: `id`, `name`, `slug` (unique), `description`, `category` (indexed), `icon`, `difficulty`, `estimated_minutes`, `is_published`, `is_sample` (distinguishes demo content), `created_at`.
- **`modules`**: `id`, `subject_id` (FK → `subjects.id`), `name`, `description`, `position`.
- **`topics`**: `id`, `module_id` (FK → `modules.id`), `name`, `slug`, `description`, `difficulty`, `estimated_minutes`, `position`, `is_published`. *(Unique constraint on `(module_id, slug)`).*
- **`topic_prerequisites`**: `id`, `topic_id` (FK → `topics.id`), `prerequisite_topic_id` (FK → `topics.id`). *(Unique constraint on `(topic_id, prerequisite_topic_id)`; service layer enforces no self-loops or cycles).*
- **`lessons`**: `id`, `topic_id` (FK → `topics.id`), `title`, `introduction`, `learning_objectives` (JSONB/Text), `estimated_minutes`, `position`, `is_published`.
- **`lesson_sections`**: `id`, `lesson_id` (FK → `lessons.id`), `title`, `section_type`, `content` (Markdown/code), `language` (nullable, for code sections), `position`.
- **`lesson_resources`**: `id`, `lesson_id` (FK → `lessons.id`), `title`, `resource_type`, `source_name`, `url`, `description`.

### Practice & Assessments
- **`questions`**: `id`, `topic_id` (FK → `topics.id`), `question_text`, `question_type` (`mcq` in v1; extensible to `numerical`, `debugging`, `coding`), `difficulty` (`easy` | `medium` | `hard`), `explanation`, `marks`, `learning_objective`, `is_published`.
- **`question_options`**: `id`, `question_id` (FK → `questions.id`), `option_text`, `is_correct`.
- **`practice_attempts`**: `id`, `user_id` (FK → `users.id`), `question_id` (FK → `questions.id`), `selected_option_id` (nullable FK → `question_options.id`), `selected_answer` (Text, for future types), `is_correct`, `attempted_at`.
- **`assessments`**: `id`, `subject_id` (FK → `subjects.id`), `topic_id` (nullable FK → `topics.id`), `title`, `description`, `duration_minutes`, `total_marks`, `is_published`.
- **`assessment_questions`**: `id`, `assessment_id` (FK → `assessments.id`), `question_id` (FK → `questions.id`), `position`, `marks`.
- **`assessment_attempts`**: `id`, `user_id` (FK → `users.id`), `assessment_id` (FK → `assessments.id`), `score`, `max_score`, `answers_json` (JSONB snapshot of submitted answers), `started_at`, `submitted_at`.

### Student Progress, Bookmarks & Sessions
- **`topic_progress`**: `id`, `user_id` (FK → `users.id`), `topic_id` (FK → `topics.id`), `status` (`not_started` | `in_progress` | `needs_revision` | `completed`), `completion_percentage`, `mastery_score`, `last_studied_at`, `updated_at`. *(Unique constraint on `(user_id, topic_id)`).*
- **`bookmarks`**: `id`, `user_id` (FK → `users.id`), `topic_id` (nullable FK → `topics.id`), `lesson_id` (nullable FK → `lessons.id`), `question_id` (nullable FK → `questions.id`), `created_at`.
- **`study_sessions`**: `id`, `user_id` (FK → `users.id`), `subject_id` (FK → `subjects.id`), `topic_id` (FK → `topics.id`), `started_at`, `ended_at`, `duration_seconds`.

---

## 3. Backend API Surface

All endpoints are prefixed with `/api`:

- **Auth:** `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `PATCH /auth/preferences`
- **Subjects:** `GET /subjects`, `GET /subjects/{id_or_slug}`, `POST /subjects` (admin), `PUT /subjects/{id}` (admin), `DELETE /subjects/{id}` (admin)
- **Topics & Modules:** `GET /subjects/{subject_id}/topics`, `GET /topics`, `GET /topics/{id}`, `POST /topics` (admin), `PUT /topics/{id}` (admin), `POST /topics/{id}/prerequisites` (admin)
- **Lessons:** `GET /topics/{topic_id}/lessons`, `GET /lessons/{lesson_id}`, `POST /lessons` (admin), `PUT /lessons/{lesson_id}` (admin), `PUT /lessons/{lesson_id}/sections/reorder` (admin)
- **Practice:** `GET /topics/{topic_id}/questions` (omits `is_correct`), `POST /questions/{question_id}/attempt` (returns correctness + explanation), `GET /practice/history`
- **Assessments:** `GET /assessments`, `GET /assessments/{id}`, `POST /assessments/{id}/start`, `POST /assessments/{id}/submit`, `GET /assessments/history`
- **Progress & Analytics:** `GET /progress/overview`, `GET /progress/subjects`, `GET /progress/topics/{topic_id}`, `POST /progress/topics/{topic_id}/complete`, `GET /dashboard/today`
- **Bookmarks:** `GET /bookmarks`, `POST /bookmarks`, `DELETE /bookmarks/{id}`

---

## 4. Security & Integrity Rules

1. **Zero Answer Leakage:** `QuestionPublicSchema` (used before submission) never includes `is_correct` or `explanation`. Only `AttemptResultSchema` / `AssessmentResultSchema` returns them post-submission.
2. **Server-Side Authorization:** Every student-owned resource checks `user_id == current_user.id`. Every admin mutation requires `require_admin`.
3. **No Code Execution:** User-submitted code is never executed on the backend in v1.
4. **Input & Output Validation:** Strict Pydantic v2 schemas on the backend; Zod schemas on the frontend; parameterized SQLAlchemy queries everywhere.

---

## 5. Future-Ready Extension Points (Post-v1)

The architecture cleanly accommodates future phases without breaking existing tables or APIs:
- **Phase A (Multi-Source Discovery):** `lesson_resources` already tracks `source_name`, `resource_type`, and `url` for external docs (PyTorch, MDN, arXiv, etc.).
- **Phase B (AI Tutor):** Can consume `lesson_sections` + `lesson_resources` as structured context via a dedicated `ai_service` without touching core CRUD.
- **Phase C (AI Question Engine):** `questions` table supports metadata tagging and additional `question_type` values.
- **Phase D (Automated Discovery):** Background workers (Redis/Celery) can be added as separate services in `docker-compose.yml`.
- **Phase E (Coding Assessments):** `questions.question_type = "coding"` and `practice_attempts.selected_answer` are already modeled; Monaco Editor is already integrated on the frontend.

