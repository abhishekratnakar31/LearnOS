# 05 — Automated Learning Path Architecture (v2 Pivot)

## 1. Architectural Shift

LearnOS is evolving from a **developer-seeded / Admin-CMS platform** into a **Student-Driven Automated Knowledge & Learning Path Engine**:
- **No Admin panel required for now:** Students directly enter a domain, select subtopics, **preview the proposed curriculum**, and trigger automated scraping and content generation.
- **Keep existing knowledge base:** Existing subjects (`Backend`, `Frontend - React`, etc.) remain in the database as canonical, reusable content that continues to be enriched over time.
- **Local-first, production-ready:** Uses `APScheduler` + `asyncio` queues locally today, with a clean service boundary to swap to **Redis + Celery + Celery Beat** for production scale later.

---

## 2. End-to-End System Architecture

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                    Next.js Frontend (Student-Only)                      │
│  /build-path (Domain → Subtopics → Interactive Preview → Live Progress) │
│  /subjects & /learn (CourseSidebar · Editorial Reader · Mermaid · Code) │
│  InlinePractice (Grounded MCQs + Theory Questions + AI Grading)         │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ /api/*
┌───────────────────────────────▼─────────────────────────────────────────┐
│                    FastAPI Backend (Python)                             │
│  1. Discovery Service    → Proposes subtopics for any user domain       │
│  2. Preview Planner      → Generates editable Module/Topic blueprint    │
│  3. Worker Queue (async) → Scrapes URLs, docs, YouTube → Synthesizes    │
│  4. Cron (APScheduler)   → Refreshes stale topics & checks dead links   │
└───────┬───────────────────────┬─────────────────────────────────────────┘
        │                       │
        ▼                       ▼
┌───────────────────┐   ┌─────────────────────────────────────────────────┐
│ External Scrapers │   │ External PostgreSQL (+ pgvector when enabled)   │
│ · Official Docs   │   │ · Canonical Subjects/Modules/Topics/Lessons     │
│ · Tavily / Web    │   │ · user_learning_paths (per-student roadmaps)    │
│ · YouTube API v3  │   │ · source_cache (deduplicated scraped pages)     │
│ · HTML→Markdown   │   │ · ingestion_jobs (live build progress)          │
└───────────────────┘   └─────────────────────────────────────────────────┘
```

---

## 3. User Flow (With Mandatory Preview Step)

1. **Domain Input:** Student enters a domain (e.g., `Backend`, `AI`, `Rust`, `Cloud`) and selects learning mode (`Beginner` or `Revision`).
2. **Subtopic Selection:** Backend queries the LLM to suggest 8–12 subtopics (e.g., `AI → [Math for AI, Machine Learning, Deep Learning, NLP, Computer Vision, GenAI]`). Student checks desired subtopics or adds custom ones.
3. **Interactive Curriculum Preview *(Before Anything Is Created)*:**
   - Backend runs a **Canonical Check** against PostgreSQL to see which topics already exist vs. which need scraping/generation.
   - Frontend displays a **Preview Modal / Page** showing:
     - Proposed Modules & ordered Topics
     - Prerequisites & estimated study time
     - Badge per topic: `Already in Library (Instant)` vs. `Will Fetch & Build`
   - Student can **toggle topics on/off, rename, or reorder** before clicking **"Confirm & Build"**.
4. **Progressive Build:**
   - **Step A (~2s):** Creates `UserLearningPath` + `Subject`/`Module`/`Topic` shell so the full roadmap is visible immediately.
   - **Step B (~8s):** Scrapes & builds Topic 1 first (Concepts + Mermaid diagram + Code + MCQs + YouTube/Doc links) so the student starts learning right away.
   - **Step C (Background):** `asyncio` worker builds remaining topics concurrently with rate-limit backoff.

---

## 4. Database Strategy: External DB & Vector DB

### A. External Database Choice
- **Current:** Dockerized PostgreSQL 16 locally (`DATABASE_URL` in `.env`).
- **External DB (Recommended):** **Supabase** or **Neon** (managed PostgreSQL free tier). Because LearnOS uses SQLAlchemy 2.x + `asyncpg`, switching to an external DB only requires updating `DATABASE_URL` in `.env`.

### B. Do We Need a Vector DB?
| Use Case | Vector DB Needed? | Why |
| :--- | :--- | :--- |
| **Building/Enriching a single Topic** | **No** | Topic context is 5–25 KB (~1,500–6,000 tokens); passing it directly to the LLM is 100% lossless. |
| **Topic-level MCQ / Theory Grading** | **No** | Exact published `lesson_sections` for that topic fit directly in the prompt. |
| **Semantic Topic Deduplication** (`"NodeJS"` vs `"Node.js"`) | **Yes (helpful)** | Embedding topic names/descriptions prevents duplicate scraping across users. |
| **Cross-Subject AI Tutor & Search** | **Yes (required)** | Searching across *all* scraped docs/subjects simultaneously requires semantic retrieval. |

- **Recommended Vector Solution:** Do **not** deploy a separate Pinecone/Chroma/Qdrant service. Enable **`pgvector`** directly inside your **external PostgreSQL (Supabase/Neon)** database so relational curriculum data and vector embeddings live in one place.

### C. New Tables for v2
- **`user_learning_paths`**: `id`, `user_id` (FK), `title`, `domain`, `learning_mode`, `subject_id` (FK), `selected_topic_ids` (JSONB), `created_at`.
- **`source_cache`**: `id`, `url` (unique), `content_hash`, `extracted_markdown`, `source_type`, `fetched_at` (prevents re-scraping the same URL).
- **`topic_embeddings`** *(when `pgvector` is enabled)*: `topic_id` (FK), `embedding` (`vector(1536)` / `vector(768)`), `updated_at`.

---

## 5. Current Goals (Local v2) vs. Future Goals (Production)

### Current Goals (Local Use)
1. **Remove `/admin` UI & Admin-only gates** from curriculum creation; empower students to build paths directly.
2. **Build Domain → Subtopic → Interactive Preview → Confirm** flow (`/build-path`).
3. **Add `source_cache` + HTML-to-Markdown scraper** (`trafilatura` / `beautifulsoup4`) alongside MDN, GitHub Docs, Tavily, and YouTube connectors.
4. **Progressive `asyncio` worker + `APScheduler` cron jobs** (weekly dead-link checker + stale-topic refresh).
5. **External PostgreSQL support** via `.env` `DATABASE_URL` (Supabase/Neon compatible).

### Future Goals (Production Scale)
1. **Distributed Queue:** Swap in-process `asyncio` worker & `APScheduler` to **Redis + Celery + Celery Beat**.
2. **Enable `pgvector`:** Add semantic topic deduplication and cross-subject AI Tutor chat.
3. **Rate Limiting & Quotas:** Per-user generation limits and LLM token usage tracking.
4. **Interactive Code Execution:** Sandboxed code runner (Judge0 / WebContainers) inside Monaco code blocks.
5. **Cloud Deployment:** Deploy Next.js (Vercel/Docker) + FastAPI/Celery workers + Managed Postgres (`pgvector`).

