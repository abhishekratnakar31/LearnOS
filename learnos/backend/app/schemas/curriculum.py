from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.curriculum import DifficultyLevel, SectionType


# --- Lesson Resources ---
class LessonResourceCreate(BaseModel):
    title: str = Field(min_length=1, max_length=220)
    resource_type: str = Field(default="documentation", max_length=60)
    source_name: str = Field(default="", max_length=120)
    url: str = Field(min_length=1, max_length=500)
    description: str = ""


class LessonResourceOut(LessonResourceCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    lesson_id: int


# --- Lesson Sections ---
class LessonSectionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    section_type: SectionType = SectionType.THEORY
    content: str = ""
    language: str | None = None
    position: int = 0


class LessonSectionUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    section_type: SectionType | None = None
    content: str | None = None
    language: str | None = None
    position: int | None = None


class LessonSectionOut(LessonSectionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    lesson_id: int


class SectionReorderRequest(BaseModel):
    section_ids: list[int]


# --- Lessons ---
class LessonCreate(BaseModel):
    topic_id: int
    title: str = Field(min_length=1, max_length=220)
    introduction: str = ""
    learning_objectives: str = ""
    estimated_minutes: int = Field(default=20, ge=1)
    position: int = 0
    is_published: bool = False
    sections: list[LessonSectionCreate] = Field(default_factory=list)
    resources: list[LessonResourceCreate] = Field(default_factory=list)


class LessonUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=220)
    introduction: str | None = None
    learning_objectives: str | None = None
    estimated_minutes: int | None = Field(default=None, ge=1)
    position: int | None = None
    is_published: bool | None = None


class LessonSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    topic_id: int
    title: str
    estimated_minutes: int
    position: int
    is_published: bool
    source_origin: str = "manual"


class LessonDetailOut(LessonSummaryOut):
    introduction: str
    learning_objectives: str
    sections: list[LessonSectionOut] = Field(default_factory=list)
    resources: list[LessonResourceOut] = Field(default_factory=list)
    previous_topic_slug: str | None = None
    next_topic_slug: str | None = None
    subject_slug: str | None = None
    topic_slug: str | None = None
    topic_name: str | None = None


# --- Topics ---
class TopicCreate(BaseModel):
    module_id: int
    name: str = Field(min_length=1, max_length=180)
    slug: str = Field(min_length=1, max_length=200)
    description: str = ""
    difficulty: DifficultyLevel = DifficultyLevel.BEGINNER
    estimated_minutes: int = Field(default=30, ge=1)
    position: int = 0
    is_published: bool = False
    prerequisite_ids: list[int] = Field(default_factory=list)


class TopicUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    slug: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    difficulty: DifficultyLevel | None = None
    estimated_minutes: int | None = Field(default=None, ge=1)
    position: int | None = None
    is_published: bool | None = None
    prerequisite_ids: list[int] | None = None


class TopicPrerequisiteUpdate(BaseModel):
    prerequisite_ids: list[int]


class TopicBriefOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str


class TopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    module_id: int
    name: str
    slug: str
    description: str
    difficulty: DifficultyLevel
    estimated_minutes: int
    position: int
    is_published: bool
    prerequisites: list[TopicBriefOut] = Field(default_factory=list)
    lesson_count: int = 0
    question_count: int = 0
    status: str = "not_started"
    mastery_score: float = 0.0


# --- Modules ---
class ModuleCreate(BaseModel):
    subject_id: int
    name: str = Field(min_length=1, max_length=160)
    description: str = ""
    position: int = 0


class ModuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = None
    position: int | None = None


class ModuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    subject_id: int
    name: str
    description: str
    position: int
    topics: list[TopicOut] = Field(default_factory=list)


# --- Subjects ---
class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    slug: str = Field(min_length=1, max_length=180)
    description: str = ""
    category: str = Field(min_length=1, max_length=120)
    icon: str = Field(default="book-open", max_length=64)
    difficulty: DifficultyLevel = DifficultyLevel.BEGINNER
    estimated_minutes: int = Field(default=60, ge=1)
    is_published: bool = False
    is_sample: bool = False


class SubjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    slug: str | None = Field(default=None, min_length=1, max_length=180)
    description: str | None = None
    category: str | None = Field(default=None, min_length=1, max_length=120)
    icon: str | None = Field(default=None, max_length=64)
    difficulty: DifficultyLevel | None = None
    estimated_minutes: int | None = Field(default=None, ge=1)
    is_published: bool | None = None


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str
    description: str
    category: str
    icon: str
    difficulty: DifficultyLevel
    estimated_minutes: int
    is_published: bool
    is_sample: bool
    created_at: datetime
    total_topics: int = 0
    completed_topics: int = 0
    progress_percentage: float = 0.0


class SubjectDetailOut(SubjectOut):
    modules: list[ModuleOut] = Field(default_factory=list)

