from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.practice import QuestionDifficulty, QuestionType


class QuestionOptionCreate(BaseModel):
    option_text: str = Field(min_length=1)
    is_correct: bool = False


class QuestionOptionPublicOut(BaseModel):
    """Public option schema — NEVER exposes is_correct."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    option_text: str


class QuestionOptionAdminOut(QuestionOptionPublicOut):
    is_correct: bool


class QuestionCreate(BaseModel):
    topic_id: int
    question_text: str = Field(min_length=1)
    question_type: QuestionType = QuestionType.MCQ
    difficulty: QuestionDifficulty = QuestionDifficulty.MEDIUM
    explanation: str = ""
    marks: int = Field(default=1, ge=1)
    learning_objective: str = ""
    is_published: bool = True
    options: list[QuestionOptionCreate] = Field(min_length=2)


class QuestionPublicOut(BaseModel):
    """Public question schema — NEVER exposes correct answer or explanation."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    topic_id: int
    question_text: str
    question_type: QuestionType
    difficulty: QuestionDifficulty
    marks: int
    learning_objective: str
    options: list[QuestionOptionPublicOut] = Field(default_factory=list)


class QuestionAdminOut(QuestionPublicOut):
    explanation: str
    is_published: bool
    options: list[QuestionOptionAdminOut] = Field(default_factory=list)


class PracticeAttemptCreate(BaseModel):
    selected_option_id: int


class GenerateQuestionsRequest(BaseModel):
    question_type: QuestionType = QuestionType.MCQ
    count: int = Field(default=3, ge=1, le=5)


class TheoryAttemptCreate(BaseModel):
    answer_text: str = Field(min_length=3, max_length=4000)


class TheoryAttemptResultOut(BaseModel):
    id: int
    question_id: int
    verdict: str
    score: float
    is_correct: bool
    feedback: str
    model_answer: str
    attempted_at: datetime
    updated_mastery_score: float


class PracticeAttemptResultOut(BaseModel):
    id: int
    question_id: int
    selected_option_id: int | None
    correct_option_id: int | None
    is_correct: bool
    explanation: str
    attempted_at: datetime
    updated_mastery_score: float


class PracticeHistoryItemOut(BaseModel):
    id: int
    question_id: int
    question_text: str
    topic_id: int
    is_correct: bool
    attempted_at: datetime


# --- Assessments ---
class AssessmentCreate(BaseModel):
    subject_id: int
    topic_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    duration_minutes: int = Field(default=15, ge=1)
    is_published: bool = True
    question_ids: list[int] = Field(min_length=1)


class AssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: int
    topic_id: int | None
    title: str
    description: str
    duration_minutes: int
    total_marks: int
    is_published: bool
    question_count: int = 0


class AssessmentDetailOut(AssessmentOut):
    questions: list[QuestionPublicOut] = Field(default_factory=list)


class AssessmentStartOut(BaseModel):
    attempt_id: int
    assessment_id: int
    started_at: datetime
    duration_minutes: int


class AssessmentSubmitRequest(BaseModel):
    attempt_id: int | None = None
    answers: dict[int, int]  # question_id -> selected_option_id


class AssessmentQuestionReviewOut(BaseModel):
    question_id: int
    question_text: str
    selected_option_id: int | None
    correct_option_id: int | None
    is_correct: bool
    marks_awarded: float
    max_marks: int
    explanation: str
    options: list[QuestionOptionAdminOut]


class AssessmentResultOut(BaseModel):
    attempt_id: int
    assessment_id: int
    assessment_title: str
    score: float
    max_score: float
    percentage: float
    started_at: datetime
    submitted_at: datetime
    review: list[AssessmentQuestionReviewOut] = Field(default_factory=list)


class AssessmentHistoryItemOut(BaseModel):
    attempt_id: int
    assessment_id: int
    assessment_title: str
    score: float
    max_score: float
    percentage: float
    submitted_at: datetime | None

