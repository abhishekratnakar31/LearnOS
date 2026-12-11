# 04 — Hybrid Content Enrichment, Diagrams & Grounded AI Practice

This document specifies the implementation plan for **Admin-triggered hybrid content retrieval**, **Mermaid.js diagram rendering**, **YouTube & web resource aggregation**, and **grounded LLM question generation & grading**—scoped cleanly to the **Admin** and **Subject/Topic** sections.

---

## 1. Core Principles

1. **Fetch Once, Publish Explicitly:** External websites and APIs are **never** scraped during student page loads. Retrieval runs **only** when an Admin triggers **"Retrieve & Enrich"** in `/admin`, saves results as a **Draft** (`is_published = false`), and goes live only when the Admin clicks **Publish**.
2. **Strictly Grounded AI:** LLM-generated MCQs and Theory questions must be derived **exclusively** from the topic's published `lesson_sections` (your `metadata/` notes + Admin-published enriched sections) and include a `source_quote` from the lesson.
3. **No Vector DB Required Yet:** Because LearnOS is already organized by `Subject → Module → Topic`, each topic's combined text is ~3KB–25KB (~1,000–6,000 tokens). Passing the full topic context directly to Gemini's 1M-token window is lossless and avoids chunking/retrieval errors. *(If cross-subject AI chat is added later, enable `pgvector` inside the existing PostgreSQL 16 instance.)*

---

## 2. Environment Variables & Free API Keys

Add to `learnos/.env` and `learnos/.env.example`:

```env
# Primary LLM (Google AI Studio free tier - gemini-2.5-flash)
GEMINI_API_KEY=

# Optional fast fallback LLM (Groq free tier)
GROQ_API_KEY=

# YouTube Data API v3 (Google Cloud free tier - 10,000 units/day)
YOUTUBE_API_KEY=

# Tavily Web Search API (free tier - 1,000 searches/month for GeeksforGeeks/blogs)
TAVILY_API_KEY=
```

*(MDN Search API and GitHub raw docs require no API keys.)*

---

## 3. Database Schema Extensions (Additive)

Minimal updates to existing SQLAlchemy models + 1 job-tracking table:

### A. `lessons` (additions)
- `source_origin`: `String(40)` (`"personal_notes"` | `"hybrid_enriched"`, default `"personal_notes"`)
- `review_status`: `String(30)` (`"published"` | `"pending_review"` | `"rejected"`, default `"published"`)

### B. `questions` (additions)
- `is_ai_generated`: `Boolean` (default `False`)
- `source_quote`: `Text` (nullable — exact excerpt from the lesson backing the question)
- `model_answer`: `Text` (nullable — ideal answer for `question_type = "theory"`)
*(Existing `QuestionType` enum already includes `"mcq"` and `"numerical"`; add `"theory"`.)*

### C. `practice_attempts` (additions)
- `ai_score`: `Float` (nullable, `0.0–100.0` for theory answers)
- `ai_feedback`: `Text` (nullable — LLM explanation of what was right/missed)

### D. `ingestion_jobs` (new table for bulk subject enrichment)
- `id`, `subject_id` (FK → `subjects.id`), `topic_id` (nullable FK → `topics.id`), `status` (`"running"` | `"completed"` | `"failed"`), `total_topics`, `completed_topics`, `error_message`, `created_at`, `completed_at`.

---

## 4. Backend Architecture

### A. LLM Provider (`backend/app/services/ai/llm_provider.py`)
- Unified async interface `generate_json(prompt: str, schema: type[BaseModel]) -> BaseModel` and `generate_text(prompt: str) -> str`.
- Uses `google-genai` (`gemini-2.5-flash`) with structured JSON output; falls back to Groq if configured and needed.

### B. Source Connectors (`backend/app/services/enrichment/connectors/`)
1. **`mdn_connector.py`**: Queries `https://developer.mozilla.org/api/v1/search?q=<topic>` and fetches top relevant MDN URLs + summaries.
2. **`github_docs_connector.py`**: Fetches raw official Markdown from `nodejs/node/doc/api/` and `reactjs/react.dev/src/content/` matched by topic keywords.
3. **`tavily_connector.py`**: Queries Tavily (`include_domains=["geeksforgeeks.org", "developer.mozilla.org", "nodejs.org", "react.dev"]`) for extra tutorial articles and summaries.
4. **`youtube_connector.py`**: Queries YouTube Data API v3 (`part=snippet`, `type=video`, `maxResults=3`, `q=<subject> <topic> tutorial`) and returns `{title, channel, url, thumbnail_url}`.

### C. Enrichment Orchestrator (`backend/app/services/enrichment/enrichment_service.py`)
For a given `topic_id`:
1. Reads existing `LessonSection` content (from your `metadata/` PDFs).
2. Runs connectors concurrently (`asyncio.gather`) with graceful degradation (if one API key is missing, skips that connector without failing).
3. Prompts Gemini to synthesize **Draft Enriched Sections** (do **not** overwrite original PDF notes):
   - **Extended Deep Dive & Edge Cases**
   - **Mermaid Architecture / Flow Diagram** (` ```mermaid ... ``` `)
   - **Revision Cheat Sheet & Interview Points**
4. Saves new `Lesson` with `is_published = False`, `review_status = "pending_review"`, `source_origin = "hybrid_enriched"`.
5. Saves discovered YouTube videos (`resource_type = "video"`) and articles (`resource_type = "documentation"` / `"article"`) into `lesson_resources`.

### D. Grounded AI Practice Service (`backend/app/services/ai/ai_practice_service.py`)
1. **Generate Questions (`generate_topic_questions(topic_id, count, question_type)`):**
   - Loads **only published** `lesson_sections` for `topic_id`.
   - Loads existing `questions.question_text` for `topic_id` to prevent duplicates.
   - Prompts Gemini with strict grounding: *"Generate {count} {mcq|theory} questions using ONLY the provided lesson text. Include an exact `source_quote`."*
   - Persists generated questions to `questions` with `is_ai_generated = True`, `is_published = True`.
2. **Grade & Explain (`evaluate_attempt`):**
   - **MCQ:** Graded deterministically on the backend. If wrong, optionally returns a concise LLM explanation of *why* the chosen option is incorrect alongside `question.explanation`.
   - **Theory:** Sends `(published_lesson_text, question_text, model_answer, student_answer)` to Gemini → returns `{verdict, score, feedback, model_answer}` → persists `PracticeAttempt` and calls `recalculate_topic_mastery()`.

---

## 5. Backend API Endpoints

### Admin Endpoints (`require_admin`)
- `POST /api/admin/topics/{topic_id}/enrich` — Enrich a single topic (creates Draft lesson + resources).
- `POST /api/admin/subjects/{subject_id}/enrich` — Starts background `IngestionJob` for all topics in a subject.
- `GET /api/admin/ingestion-jobs/{job_id}` — Poll bulk enrichment progress.
- `GET /api/admin/drafts` — List all `pending_review` lessons with their sections and resources.
- `POST /api/admin/lessons/{lesson_id}/publish` — Sets `is_published = True`, `review_status = "published"`.
- `DELETE /api/admin/lessons/{lesson_id}` — Discard a rejected draft.

### Student Practice Endpoints (`get_current_user`)
- `POST /api/topics/{topic_id}/questions/generate` — Body: `{ "question_type": "mcq" | "theory", "count": 3 }` → generates & saves fresh grounded questions and returns `QuestionPublicOut[]`.
- `POST /api/questions/{question_id}/attempt-theory` — Body: `{ "answer_text": "..." }` → LLM grades answer against lesson content and returns `{ verdict, score, feedback, model_answer, updated_mastery_score }`.

---

## 6. Frontend Changes (Admin & Subject/Topic Workspace Only)

### 1. Mermaid Diagram Renderer (`components/MermaidDiagram.tsx` + `MarkdownMathRenderer.tsx`)
- Install `mermaid` npm package.
- In `MarkdownMathRenderer.tsx`, detect `language-mermaid` fenced code blocks and render `<MermaidDiagram chart={raw} />` (theme-aware SVG for light/dark mode).

### 2. YouTube & Resource Cards (`components/LessonContentView.tsx`)
- Group `lesson.resources` cleanly:
  - **Related Videos (`resource_type === "video"`):** Clean video cards with title, channel/source, and external link (or optional click-to-embed YouTube iframe).
  - **Articles & Official Docs:** Clean links for MDN, Node.js, React, and GeeksforGeeks.

### 3. Enhanced Inline Practice (`components/InlineTopicPractice.tsx`)
- Add filter/mode toggle: **All / MCQs / Theory Questions**.
- Add **"Generate Fresh Questions"** button (calls `POST /topics/{id}/questions/generate`).
- For **Theory Questions**: render a `<textarea>` + **"Check Answer with AI"** button, displaying the `verdict`, `score`, `feedback`, and `model_answer` grounded in the lesson.

### 4. Admin Enrichment & Draft Review (`app/admin/page.tsx`)
- Add **"Retrieve & Enrich"** button next to Subjects and Topics (with live job progress indicator).
- Add **"Pending Drafts"** review section where Admin can inspect generated sections, Mermaid diagrams, and YouTube links, edit if needed, and click **Publish** or **Discard**.

---

## 7. Implementation Order

1. **Step 1 — Visuals & Resources UI:** Add `mermaid` rendering to `MarkdownMathRenderer.tsx` and video/resource cards to `LessonContentView.tsx`.
2. **Step 2 — Schema & AI/Enrichment Services:** Add DB columns + `IngestionJob` model, `llm_provider.py`, connectors (`mdn`, `github_docs`, `tavily`, `youtube`), and `enrichment_service.py`.
3. **Step 3 — Admin UI:** Wire "Retrieve & Enrich" + "Pending Drafts → Publish" in `/admin`.
4. **Step 4 — Grounded AI Practice:** Implement `ai_practice_service.py` + endpoints + Theory/Generate UI in `InlineTopicPractice.tsx`.
5. **Step 5 — Tests:** Add pytest coverage (mocking external APIs/LLM) verifying draft isolation (students cannot see `pending_review` drafts), grounded question persistence, and theory grading mastery updates.

