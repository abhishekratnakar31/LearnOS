from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.progress import TopicStatus


class TopicProgressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    topic_id: int
    topic_name: str | None = None
    topic_slug: str | None = None
    status: TopicStatus
    completion_percentage: float
    mastery_score: float
    last_studied_at: datetime | None = None


class SubjectProgressOut(BaseModel):
    subject_id: int
    subject_name: str
    subject_slug: str
    category: str
    total_topics: int
    completed_topics: int
    in_progress_topics: int
    needs_revision_topics: int
    average_mastery: float
    progress_percentage: float


class TodayRecommendationItem(BaseModel):
    kind: str  # "revise" | "practice" | "learn" | "assessment"
    title: str
    subtitle: str
    href: str


class ProgressOverviewOut(BaseModel):
    total_subjects: int
    subjects_started: int
    total_topics: int
    topics_completed: int
    topics_in_progress: int
    topics_needs_revision: int
    learning_streak_days: int
    questions_attempted: int
    questions_correct: int
    practice_accuracy: float
    recent_activity: list[TopicProgressOut] = Field(default_factory=list)
    weak_areas: list[TopicProgressOut] = Field(default_factory=list)
    recommended_next: TodayRecommendationItem | None = None
    todays_learning: list[TodayRecommendationItem] = Field(default_factory=list)


class BookmarkCreate(BaseModel):
    topic_id: int | None = None
    lesson_id: int | None = None
    question_id: int | None = None


class BookmarkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    topic_id: int | None
    lesson_id: int | None
    question_id: int | None
    created_at: datetime
    title: str = ""
    href: str = ""
