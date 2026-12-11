# 01 — Product Vision & Functional Requirements

## 1. Product Vision

**LearnOS** is a centralized, personalized technical learning and revision platform. Unlike generic Learning Management Systems (LMS) or passive note-taking apps, LearnOS unifies:
- Structured curriculum & conceptual theory
- Mathematical foundations
- Practical code implementations
- Topic-wise practice & diagnostic assessments
- Progress, weak-area detection, and mastery analytics

The v1 release focuses on building a **rock-solid core learning, revision, and CMS foundation** that can later evolve into an AI-assisted, multi-source knowledge environment without requiring an architectural rewrite.

---

## 2. Target Users

### User A: Beginner (*Learn from Scratch*)
A student or developer learning a subject with minimal prior background.
- **Needs:** Prerequisite checks, foundational concepts, step-by-step explanations, intuitive examples, math foundations, code implementations, post-topic exercises, and clear completion tracking.

### User B: Revision Student (*Revise What I Know*)
A student who has already studied a subject (e.g., in college) and wants fast, targeted revision.
- **Needs:** Direct topic selection, concise summaries, key definitions & formulas, common mistakes, interview-relevant points, quick diagnostic quizzes, weak-concept identification, and targeted revision recommendations—without being forced through introductory lessons.

### User C: Continuous Learner *(Future Phase Support)*
A student or engineer going beyond college syllabi into advanced concepts, industry applications, research papers, and official documentation.
- **v1 Support:** Cleanly structured external resource references (`lesson_resources`) and extensible architecture; automated discovery and AI tutoring are deferred to future phases.

---

## 3. Core Product Principle: One Unified Curriculum

There is **one** curriculum database. Both learning modes access the exact same `Subject → Module → Topic → Lesson` records.

- **Mode switching** is non-destructive: switching between *Learn from Scratch* and *Revise What I Know* changes how content is prioritized and presented, never erasing progress.
- **Learner autonomy:** Revision students can expand full theory anytime; beginners can skip topics they already know.

### Mode Presentation Differences

| Aspect | Learn from Scratch | Revise What I Know |
| :--- | :--- | :--- |
| **Entry Point** | Prerequisite check → Introduction | Concise Overview → Quick Diagnostic |
| **Primary Sections** | Objectives, Intro, Theory, Math, Visuals, Worked Examples, Code, Applications, Summary | Overview, Key Definitions, Formulas, Key Concepts, Common Mistakes, Interview Points, Code |
| **Full Theory** | Shown inline in full sequence | Available via expandable sections / "Read Full Theory" toggle |
| **Practice Flow** | End-of-lesson exercises → Assessment | Diagnostic quiz → Weak-area revision → Targeted practice |

---

## 4. Functional Requirements by Module

### Module 1: Authentication & User Preferences
- Registration, Login, Logout, Current User (`/me`).
- Password hashing using Argon2.
- HTTP-only cookie session management + server-side validation.
- Roles: `student` and `admin`.
- Students can only read/write their own progress, attempts, study sessions, and bookmarks.
- Admins can manage all curriculum content.
- User profile stores `preferred_learning_mode` (`scratch` | `revision`).

### Module 2: Dashboard
Displays:
- Personalized greeting, user profile summary, current learning mode.
- Metrics: Total subjects, topics completed, topics in progress, learning streak, questions attempted, practice accuracy.
- Sections:
  - **Today's Learning** (rule-based in v1: e.g., topics marked `Needs Revision`, incomplete topics in active subjects, recommended next topic, practice prompts).
  - **Continue Learning** (last studied topic/lesson).
  - **Weak Areas** (topics with low practice/assessment accuracy).
  - **Bookmarked Topics** & **Recent Learning Activity**.

### Module 3: Subject Explorer
- Displays subjects grouped/filterable by category, difficulty, estimated learning time, total topics, and student progress percentage.
- Initial categories match the student's existing study folders:
  `DL`, `OS`, `CV`, `Computer Architecture`, `GenAI`, `GO`, `Backend`, `Frontend - React`, `HLD`, `System Design`, `DS`.
- Admins can create, edit, publish/unpublish, and archive subjects without code changes.

### Module 4: Topic & Curriculum Explorer
- Displays a subject's modules and ordered topics.
- Each topic shows: description, difficulty, prerequisites, learning status (`Not Started`, `In Progress`, `Needs Revision`, `Completed`), estimated duration, lesson count, and practice question count.
- Supports topic prerequisites (validated as a Directed Acyclic Graph) and navigation between related topics.

### Module 5: Learning Mode Selection
- Selected during onboarding (first login) and changeable anytime from the navbar/profile.
- Immediately updates lesson rendering and dashboard recommendations.

### Module 6: Lesson Viewer
- Supports 14 structured section types (admins can add, remove, and reorder sections per lesson):
  1. Introduction
  2. Learning Objectives
  3. Prerequisites
  4. Theory and Explanation
  5. Important Terminology
  6. Mathematical Explanation
  7. Visual Explanation
  8. Worked Examples
  9. Practical Code Implementation
  10. Real-World Applications
  11. Common Mistakes
  12. Summary
  13. Practice Questions
  14. References & Additional Resources
- Rich rendering: Markdown (GFM), KaTeX math formulas, syntax-highlighted/Monaco code blocks with copy button, tables, images/diagrams, and external resource links.
- Actions: Previous/Next topic navigation, Bookmark toggle, Mark as Completed, automatic session tracking.

### Module 7: Practice Engine
- Topic-wise MCQs filterable by difficulty.
- Question metadata: text, subject, topic, difficulty, type, options, explanation, marks, learning objectives.
- **Security rule:** Correct answers and explanations are **never** returned by the API before the student submits an attempt.
- Tracks attempt history, correct/incorrect counts, and question bookmarking.
- Data model extensible for future numerical, debugging, and coding questions.

### Module 8: Basic Assessments
- Topic/subject-level assessments composed of question-bank MCQs.
- Features: instructions, question count, time limit, total marks, question navigator, previous/next controls, submit confirmation, result summary with per-question explanations, and assessment history.

### Module 9: Learning Analytics
- Tracks subjects started, topics started/completed, lesson completion, assessment attempts, accuracy, last studied date, and revision status.
- **Honest Mastery Rule:** Completing a lesson marks the lesson/topic as `Completed` for reading, **not** mastered. `mastery_score` is derived from practice accuracy and assessment performance using transparent, configurable rules. Topics scoring below threshold transition to `Needs Revision`.

### Module 10: Admin Content Management System (CMS)
- Protected `/admin` routes for managing:
  - Subjects (create, edit, publish/unpublish, archive)
  - Modules (create, edit, reorder)
  - Topics & Prerequisites (create, edit, DAG validation)
  - Lessons, Lesson Sections (add/remove/reorder), Code Examples, External Resources
  - Practice Questions & Options
  - Assessments & Question assignments

---

## 5. Non-Goals for Initial Release (v1)

To ensure a reliable, working core product, the following are **explicitly excluded** from v1:
- AI chatbots, LLM-generated questions, or vector databases
- Automated web scraping, RSS ingestion, or scheduled background jobs (Celery/Redis)
- Sandboxed code execution (Judge0)
- Hardcoded dummy frontend data substituting for real APIs
- Fabricated notes claiming to come from the student's local study folders

