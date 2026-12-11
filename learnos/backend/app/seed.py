import asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal, Base, engine
from app.core.security import hash_password
from app.models.curriculum import (
    DifficultyLevel,
    Lesson,
    LessonResource,
    LessonSection,
    Module,
    SectionType,
    Subject,
    Topic,
    TopicPrerequisite,
)
from app.models.practice import (
    Assessment,
    AssessmentQuestion,
    Question,
    QuestionDifficulty,
    QuestionOption,
    QuestionType,
)
from app.models.user import LearningMode, User, UserRole

INITIAL_CATEGORIES = [
    ("DL", "dl", "Deep Learning", "brain"),
    ("OS", "os", "Operating Systems", "cpu"),
    ("CV", "cv", "Computer Vision", "eye"),
    ("Computer Architecture", "computer-architecture", "Computer Architecture", "layers"),
    ("GenAI", "genai", "Generative AI", "sparkles"),
    ("GO", "go", "Go Programming", "terminal"),
    ("Backend", "backend", "Backend Development", "server"),
    ("Frontend - React", "frontend-react", "Frontend Development with React", "layout"),
    ("HLD", "hld", "High-Level Design", "network"),
    ("System Design", "system-design", "System Design", "git-branch"),
    ("DS", "ds", "Data Structures & Algorithms", "code"),
]


async def seed_database(db: AsyncSession) -> None:
    # 1. Users
    admin_res = await db.execute(select(User).where(User.email == "admin@learnos.dev"))
    if not admin_res.scalar_one_or_none():
        db.add(
            User(
                name="LearnOS Admin",
                email="admin@learnos.dev",
                password_hash=hash_password("Admin123!"),
                role=UserRole.ADMIN,
                preferred_learning_mode=LearningMode.SCRATCH,
            )
        )

    student_res = await db.execute(select(User).where(User.email == "student@learnos.dev"))
    if not student_res.scalar_one_or_none():
        db.add(
            User(
                name="Demo Student",
                email="student@learnos.dev",
                password_hash=hash_password("Student123!"),
                role=UserRole.STUDENT,
                preferred_learning_mode=LearningMode.SCRATCH,
            )
        )

    # 2. Initial 11 categories (empty shells ready for your notes, no fabricated content)
    for cat_name, slug, desc, icon in INITIAL_CATEGORIES:
        existing = await db.execute(select(Subject).where(Subject.slug == slug))
        if not existing.scalar_one_or_none():
            db.add(
                Subject(
                    name=cat_name,
                    slug=slug,
                    description=f"{desc} — Ready for your structured modules, topics, and study notes.",
                    category=cat_name,
                    icon=icon,
                    difficulty=DifficultyLevel.BEGINNER,
                    estimated_minutes=120,
                    is_published=True,
                    is_sample=False,
                )
            )

    # 3. Sample Demonstration Curriculum (clearly marked is_sample=True)
    ml_res = await db.execute(select(Subject).where(Subject.slug == "machine-learning-sample"))
    if ml_res.scalar_one_or_none():
        from app.seed_metadata_courses import seed_metadata_courses
        await seed_metadata_courses(db)
        await db.commit()
        return

    ml_subject = Subject(
        name="Machine Learning (Sample Curriculum)",
        slug="machine-learning-sample",
        description="Sample demonstration curriculum illustrating LearnOS dual-mode lessons, math formulas, code examples, practice MCQs, and assessments.",
        category="Machine Learning & AI",
        icon="cpu",
        difficulty=DifficultyLevel.BEGINNER,
        estimated_minutes=180,
        is_published=True,
        is_sample=True,
    )
    db.add(ml_subject)
    await db.flush()

    mod_sup = Module(
        subject_id=ml_subject.id,
        name="Supervised Learning & Regression",
        description="Core concepts of supervised learning, linear models, and optimization.",
        position=1,
    )
    db.add(mod_sup)
    await db.flush()

    topic_math = Topic(
        module_id=mod_sup.id,
        name="Mathematics for Machine Learning",
        slug="math-for-ml",
        description="Vectors, matrices, partial derivatives, and loss minimization intuition.",
        difficulty=DifficultyLevel.BEGINNER,
        estimated_minutes=30,
        position=1,
        is_published=True,
    )
    topic_lr = Topic(
        module_id=mod_sup.id,
        name="Linear Regression",
        slug="linear-regression",
        description="Predicting continuous targets using a linear hypothesis, MSE cost, and gradient descent.",
        difficulty=DifficultyLevel.BEGINNER,
        estimated_minutes=45,
        position=2,
        is_published=True,
    )
    topic_gd = Topic(
        module_id=mod_sup.id,
        name="Gradient Descent Optimization",
        slug="gradient-descent",
        description="Iterative parameter updates, learning rate selection, and convergence behavior.",
        difficulty=DifficultyLevel.INTERMEDIATE,
        estimated_minutes=35,
        position=3,
        is_published=True,
    )
    db.add_all([topic_math, topic_lr, topic_gd])
    await db.flush()

    db.add(TopicPrerequisite(topic_id=topic_lr.id, prerequisite_topic_id=topic_math.id))
    db.add(TopicPrerequisite(topic_id=topic_gd.id, prerequisite_topic_id=topic_lr.id))

    lesson_lr = Lesson(
        topic_id=topic_lr.id,
        title="Linear Regression: From Intuition to Implementation",
        introduction="Linear Regression models the linear relationship between input features and a continuous target variable.",
        learning_objectives="Understand the linear hypothesis; Formulate Mean Squared Error (MSE); Derive and apply Gradient Descent updates; Implement Linear Regression in Python.",
        estimated_minutes=45,
        position=1,
        is_published=True,
    )
    db.add(lesson_lr)
    await db.flush()

    sections = [
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Introduction",
            section_type=SectionType.INTRODUCTION,
            content="Linear Regression is one of the foundational algorithms in **Supervised Learning**. Given labeled pairs $(x^{(i)}, y^{(i)})$, our goal is to learn a linear function that predicts $y$ from $x$ with minimal error.",
            position=1,
        ),
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Theory & Intuition",
            section_type=SectionType.THEORY,
            content="Imagine predicting house prices from square footage. If price grows roughly proportionally with area, a straight line $\\hat{y} = wx + b$ captures the trend. Training means finding the slope $w$ and intercept $b$ that best fit the observed data.",
            position=2,
        ),
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Key Terminology",
            section_type=SectionType.TERMINOLOGY,
            content="- **Hypothesis ($\\hat{y}$):** Predicted output for input $x$.\n- **Weights ($w$):** Learned feature coefficients.\n- **Bias ($b$):** Intercept term shifting the line.\n- **Residuals ($y - \\hat{y}$):** Prediction errors.",
            position=3,
        ),
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Mathematical Foundation & Cost Function",
            section_type=SectionType.MATH,
            content="For $m$ training examples, the **Mean Squared Error (MSE)** cost function is:\n\n$$J(w, b) = \\frac{1}{2m} \\sum_{i=1}^{m} \\left( \\hat{y}^{(i)} - y^{(i)} \\right)^2$$\n\nTaking partial derivatives gives the gradients:\n\n$$\\frac{\\partial J}{\\partial w} = \\frac{1}{m} \\sum_{i=1}^{m} (\\hat{y}^{(i)} - y^{(i)}) x^{(i)}, \\quad \\frac{\\partial J}{\\partial b} = \\frac{1}{m} \\sum_{i=1}^{m} (\\hat{y}^{(i)} - y^{(i)})$$",
            position=4,
        ),
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Practical Python Implementation",
            section_type=SectionType.CODE,
            language="python",
            content="import numpy as np\n\ndef fit_linear_regression(X: np.ndarray, y: np.ndarray, lr: float = 0.01, epochs: int = 1000):\n    m = len(y)\n    w, b = 0.0, 0.0\n    for _ in range(epochs):\n        y_pred = w * X + b\n        dw = (1 / m) * np.sum((y_pred - y) * X)\n        db = (1 / m) * np.sum(y_pred - y)\n        w -= lr * dw\n        b -= lr * db\n    return w, b\n",
            position=5,
        ),
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Common Mistakes",
            section_type=SectionType.COMMON_MISTAKES,
            content="- **Unscaled features:** Gradient descent converges slowly or diverges if features have vastly different scales.\n- **Learning rate too high:** Causes cost $J(w, b)$ to oscillate or explode.\n- **Ignoring multicollinearity:** Correlated features make closed-form weights unstable.",
            position=6,
        ),
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Interview-Relevant Points",
            section_type=SectionType.INTERVIEW_POINTS,
            content="- Know the difference between **Normal Equation** $O(d^3)$ and **Gradient Descent** $O(k \\cdot m \\cdot d)$.\n- Explain why MSE is convex for linear models (guaranteed global minimum).\n- Discuss $R^2$ vs. RMSE for evaluation.",
            position=7,
        ),
        LessonSection(
            lesson_id=lesson_lr.id,
            title="Quick Summary",
            section_type=SectionType.SUMMARY,
            content="Linear Regression fits $\\hat{y} = wx + b$ by minimizing MSE $J(w,b)$. Because MSE is convex, gradient descent reliably converges to the global minimum when the learning rate is well-chosen.",
            position=8,
        ),
    ]
    db.add_all(sections)
    db.add(
        LessonResource(
            lesson_id=lesson_lr.id,
            title="Scikit-Learn Linear Models Documentation",
            resource_type="documentation",
            source_name="scikit-learn",
            url="https://scikit-learn.org/stable/modules/linear_model.html",
            description="Official reference for Ordinary Least Squares and Ridge/Lasso variants.",
        )
    )

    # Practice Questions
    q1 = Question(
        topic_id=topic_lr.id,
        question_text="Why is Mean Squared Error (MSE) convenient to optimize for Linear Regression?",
        question_type=QuestionType.MCQ,
        difficulty=QuestionDifficulty.EASY,
        explanation="MSE for a linear hypothesis is a convex quadratic function, guaranteeing a single global minimum.",
        marks=2,
        learning_objective="Understand cost function convexity",
        is_published=True,
    )
    q2 = Question(
        topic_id=topic_lr.id,
        question_text="What typically happens if the learning rate α in Gradient Descent is set too large?",
        question_type=QuestionType.MCQ,
        difficulty=QuestionDifficulty.EASY,
        explanation="A learning rate that is too large overshoots the minimum, causing the cost to oscillate or diverge.",
        marks=2,
        learning_objective="Understand learning rate behavior",
        is_published=True,
    )
    q3 = Question(
        topic_id=topic_lr.id,
        question_text="When is Gradient Descent preferred over the Normal Equation?",
        question_type=QuestionType.MCQ,
        difficulty=QuestionDifficulty.MEDIUM,
        explanation="The Normal Equation requires inverting a d×d matrix in O(d³) time, which is slow when the number of features d is very large.",
        marks=2,
        learning_objective="Compare Normal Equation and Gradient Descent",
        is_published=True,
    )
    db.add_all([q1, q2, q3])
    await db.flush()

    db.add_all(
        [
            QuestionOption(question_id=q1.id, option_text="It is convex and differentiable everywhere", is_correct=True),
            QuestionOption(question_id=q1.id, option_text="It has many local minima for regularization", is_correct=False),
            QuestionOption(question_id=q1.id, option_text="It requires no matrix operations", is_correct=False),
            QuestionOption(question_id=q2.id, option_text="The algorithm overshoots and may diverge", is_correct=True),
            QuestionOption(question_id=q2.id, option_text="Training immediately reaches zero error", is_correct=False),
            QuestionOption(question_id=q2.id, option_text="The model automatically switches to L1 loss", is_correct=False),
            QuestionOption(question_id=q3.id, option_text="When the number of features d is very large", is_correct=True),
            QuestionOption(question_id=q3.id, option_text="When the dataset has fewer than 10 rows", is_correct=False),
            QuestionOption(question_id=q3.id, option_text="When features are strictly binary", is_correct=False),
        ]
    )

    assessment = Assessment(
        subject_id=ml_subject.id,
        topic_id=topic_lr.id,
        title="Linear Regression Checkpoint",
        description="Quick assessment covering Linear Regression fundamentals, cost function, and optimization.",
        duration_minutes=10,
        total_marks=6,
        is_published=True,
    )
    db.add(assessment)
    await db.flush()

    for idx, q in enumerate([q1, q2, q3]):
        db.add(AssessmentQuestion(assessment_id=assessment.id, question_id=q.id, position=idx, marks=q.marks))

    await db.commit()

    from app.seed_metadata_courses import seed_metadata_courses
    await seed_metadata_courses(db)


async def _ensure_v1_5_columns(conn) -> None:
    """Safely add v1.5 columns on existing PostgreSQL databases without wiping data."""
    if conn.dialect.name != "postgresql":
        return
    stmts = [
        "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS source_origin VARCHAR(40) NOT NULL DEFAULT 'personal_notes'",
        "ALTER TABLE lessons ADD COLUMN IF NOT EXISTS review_status VARCHAR(30) NOT NULL DEFAULT 'published'",
        "ALTER TABLE questions ADD COLUMN IF NOT EXISTS is_ai_generated BOOLEAN NOT NULL DEFAULT FALSE",
        "ALTER TABLE questions ADD COLUMN IF NOT EXISTS source_quote TEXT",
        "ALTER TABLE questions ADD COLUMN IF NOT EXISTS model_answer TEXT",
        "ALTER TABLE practice_attempts ADD COLUMN IF NOT EXISTS ai_score DOUBLE PRECISION",
        "ALTER TABLE practice_attempts ADD COLUMN IF NOT EXISTS ai_feedback TEXT",
    ]
    for sql in stmts:
        await conn.execute(text(sql))


async def main() -> None:
    if engine.dialect.name == "postgresql":
        async with engine.connect() as raw_conn:
            try:
                autocommit_conn = await raw_conn.execution_options(isolation_level="AUTOCOMMIT")
                await autocommit_conn.execute(
                    text("ALTER TYPE questiontype ADD VALUE IF NOT EXISTS 'theory'")
                )
            except Exception:
                pass
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await _ensure_v1_5_columns(conn)
    async with AsyncSessionLocal() as session:
        await seed_database(session)
    print("Seed completed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
