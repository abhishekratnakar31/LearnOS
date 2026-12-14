# 07 — Built-In Code Editor, Safe Sandbox & LLM Code Reviewer

> **Scope:** Implementation plan for adding an interactive VS Code–style coding playground and LeetCode-style test runner + LLM code reviewer inside LearnOS. (Self-hosted LLM infrastructure is intentionally out of scope for this document.)

---

## 1. Goals & User Experience

Students studying any coding or CS topic (e.g. *Two Pointers*, *Dynamic Programming*, *Async JavaScript*, *Rust Ownership*) should be able to:

1. Switch to a **`Coding Practice`** tab right inside any topic (`/subjects/[subjectSlug]/topics/[topicSlug]`), alongside `Concepts`, `Code Examples`, and `Practice MCQs`.
2. Write and run code in a **Monaco Editor** (the VS Code engine) with syntax highlighting, autocomplete, dark/light theme sync, and starter templates.
3. Execute code against **visible & hidden test cases** safely (never running untrusted code inside FastAPI).
4. Submit their solution to receive:
   - **Deterministic test results** (passed/failed cases, runtime in ms, actual vs expected output).
   - **LLM Code Review** covering correctness, edge cases, exact **Time & Space Complexity** (`O(...)`), code quality, and optimization hints.
5. View their **submission history** per problem and earn topic mastery credit.

---

## 2. Architecture Overview

```
┌────────────────────────────────────────────────────────────────────┐
│ Frontend (Next.js App Router)                                      │
│  Topic Page -> [Coding Practice Tab]                               │
│   ├── Problem Statement + Constraints + Examples                   │
│   ├── Monaco Editor (@monaco-editor/react) + Language Selector     │
│   ├── Run (In-Browser Pyodide/Worker OR Backend Sandbox)           │
│   └── Submit -> Test Results + LLM Complexity & Quality Review     │
└───────────────────────────────┬────────────────────────────────────┘
                                │ REST API (/api/coding/*)
┌───────────────────────────────▼────────────────────────────────────┐
│ Backend (FastAPI)                                                  │
│  ├── Coding Problem Generator / Loader (QuestionType.CODING)       │
│  ├── Sandbox Client (Piston / Judge0 Docker container)             │
│  ├── LLM Code Reviewer Service (uses existing llm_provider.py)     │
│  └── PostgreSQL (coding_problems / code_submissions)               │
└───────────────────────────────┬────────────────────────────────────┘
                                │ HTTP (isolated network)
┌───────────────────────────────▼────────────────────────────────────┐
│ Isolated Execution Sandbox (Piston or Judge0 container)            │
│  └── Python, JavaScript, TypeScript, C++, Java, Go, Rust           │
└────────────────────────────────────────────────────────────────────┘
```

---

## 3. Execution Strategy (Safe Sandboxing)

**Hard Rule:** Never execute user-submitted code with `eval()` or `exec()` inside the FastAPI backend process.

### Phase 1 — Instant In-Browser Execution (Zero Server Cost)
- **Python:** Run via **Pyodide** (WebAssembly CPython loaded lazily in a Web Worker in the browser).
- **JavaScript / TypeScript:** Run inside an isolated browser **Web Worker** with a timeout guard (e.g. `2000ms` terminate-on-hang).
- **Pros:** Zero backend CPU/memory overhead, instant feedback, works offline/locally with `.venv`.

### Phase 2 — Multi-Language Docker Sandbox (C++, Java, Go, Rust, Python, JS)
- Run **Piston** (`ghcr.io/engineer-man/piston`) or **Judge0** as a separate Docker service with no network access and strict CPU/RAM/timeout limits (`timeout=3s`, `memory_limit=128MB`).
- Backend `sandbox_service.py` sends `{ language, code, stdin }` to the sandbox container and collects `{ stdout, stderr, exit_code, runtime_ms }`.

---

## 4. Database Schema Extensions

`backend/app/models/practice.py` already defines `QuestionType.CODING = "coding"`. We extend it cleanly without breaking existing MCQs or theory questions:

### 4.1 New Table: `coding_problems` (1-to-1 with `questions` where `question_type == "coding"`)
| Column | Type | Purpose |
|---|---|---|
| `id` | `Integer` PK | Primary key |
| `question_id` | `Integer` FK (`questions.id`, unique, cascade) | Links to the topic & difficulty |
| `title` | `String(200)` | Short problem title (e.g. *Two Sum*) |
| `constraints` | `Text` | Input bounds (e.g. `1 <= n <= 10^5`) |
| `starter_code_json` | `Text` (JSON) | Map of `{ "python": "...", "javascript": "..." }` |
| `test_cases_json` | `Text` (JSON) | List of `{ "input": "...", "expected_output": "...", "is_hidden": bool }` |
| `optimal_complexity` | `String(120)` | Target complexity (e.g. `Time: O(n), Space: O(n)`) |

### 4.2 New Table: `code_submissions`
| Column | Type | Purpose |
|---|---|---|
| `id` | `Integer` PK | Primary key |
| `user_id` | `Integer` FK (`users.id`, cascade) | Student who submitted |
| `question_id` | `Integer` FK (`questions.id`, cascade) | Problem reference |
| `language` | `String(40)` | `python`, `javascript`, `cpp`, `java`, `go`, `rust` |
| `code` | `Text` | Submitted source code |
| `passed_tests` | `Integer` | Count of passing test cases |
| `total_tests` | `Integer` | Total test cases run |
| `status` | `String(40)` | `accepted`, `wrong_answer`, `runtime_error`, `tle` |
| `runtime_ms` | `Integer` | Execution time in ms |
| `llm_review_json` | `Text` (JSON) | Structured review from LLM |
| `submitted_at` | `DateTime(tz)` | Timestamp |

---

## 5. Backend API & Services

### 5.1 Endpoints (`backend/app/api/coding.py`)
- `GET /api/coding/topics/{topic_id}/problems` — List coding problems for a topic (hides `is_hidden: true` test cases).
- `POST /api/coding/topics/{topic_id}/generate` — Generate 1–2 topic-grounded coding problems (starter code + test cases) using `llm_provider.py` when a coding topic doesn't have any yet.
- `POST /api/coding/problems/{question_id}/run` — Run against **visible** test cases (or custom stdin) without saving a submission.
- `POST /api/coding/problems/{question_id}/submit` — Run against **all** (visible + hidden) test cases, invoke `review_code_submission()`, persist `code_submissions`, update topic mastery, and return `{ test_results, review }`.
- `GET /api/coding/problems/{question_id}/submissions` — Return past submissions + reviews for the current user.

### 5.2 LLM Code Reviewer (`backend/app/services/ai/code_reviewer_service.py`)
On `submit`, send `[Problem Description] + [Language] + [Submitted Code] + [Test Results]` to `generate_json()` and return a strict JSON structure:

```json
{
  "correctness_summary": "Passes all 6 test cases, including empty input and duplicates.",
  "edge_cases_missed": ["Does not guard against negative values if constraints change"],
  "time_complexity": "O(n)",
  "space_complexity": "O(n)",
  "complexity_explanation": "Single pass over the array with O(1) average hash map lookups.",
  "code_quality_score": 8.5,
  "suggestions": [
    "Use enumerate(nums) instead of range(len(nums)) for cleaner Python."
  ],
  "optimization_hint": "Already optimal in time; space cannot be improved below O(n) without sorting."
}
```

---

## 6. Frontend Components (`learnos/frontend/`)

1. **`components/CodePlayground.tsx`**
   - Split-pane layout (left: problem description, examples, constraints, submission history; right: Monaco Editor + Run/Submit toolbar + bottom console/review panel).
   - Uses `@monaco-editor/react` synced with `useTheme()` (`vs-dark` / `light`).
   - Persists draft code per `(question_id, language)` in `localStorage` so refreshing doesn't lose work.
2. **`components/CodeReviewPanel.tsx`**
   - Displays **Test Case Results** (pass/fail chips, expected vs actual diff on failure).
   - Displays **Complexity Badges** (`Time: O(...)`, `Space: O(...)`), **Edge Cases**, **Code Quality Suggestions**, and an expandable **Optimization Hint**.
3. **Topic Page Integration (`app/subjects/[subjectSlug]/topics/[topicSlug]/page.tsx`)**
   - Add a **`Coding Practice`** tab button next to `Practice MCQs` whenever the topic has coding problems (or a **"Generate Coding Challenge"** button for programming/DSA topics).

---

## 7. Phased Rollout

| Phase | Deliverable | Key Files |
|---|---|---|
| **Phase 1: DB & Schemas** | `CodingProblem` & `CodeSubmission` SQLAlchemy models + Alembic migration + Pydantic schemas | `backend/app/models/practice.py`, `backend/app/schemas/coding.py` |
| **Phase 2: Sandbox & Runner** | In-browser Pyodide/Web Worker runner for Python & JS + test harness | `frontend/lib/browserRunner.ts` |
| **Phase 3: API & LLM Reviewer** | `/api/coding/*` router + `code_reviewer_service.py` + problem generator | `backend/app/api/coding.py`, `backend/app/services/ai/code_reviewer_service.py` |
| **Phase 4: Monaco UI** | Install `@monaco-editor/react`, build `CodePlayground.tsx` & `CodeReviewPanel.tsx`, wire tab into topic page | `frontend/components/CodePlayground.tsx`, `frontend/app/subjects/[subjectSlug]/topics/[topicSlug]/page.tsx` |
| **Phase 5: Multi-Lang Sandbox** | Add Piston Docker container + `sandbox_service.py` for C++, Java, Go, and Rust | `docker-compose.yml`, `backend/app/services/sandbox_service.py` |

