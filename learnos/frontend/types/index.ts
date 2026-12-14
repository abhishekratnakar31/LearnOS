export type UserRole = "student" | "admin";
export type LearningMode = "scratch" | "revision";
export type DifficultyLevel = "beginner" | "intermediate" | "advanced";
export type TopicStatus = "not_started" | "in_progress" | "needs_revision" | "completed";

export interface User {
  id: number;
  name: string;
  email: string;
  role: UserRole;
  preferred_learning_mode: LearningMode;
  created_at: string;
}

export interface Subject {
  id: number;
  name: string;
  slug: string;
  description: string;
  category: string;
  icon: string;
  difficulty: DifficultyLevel;
  estimated_minutes: number;
  is_published: boolean;
  is_sample: boolean;
  created_at: string;
  total_topics: number;
  completed_topics: number;
  progress_percentage: number;
}

export interface TopicBrief {
  id: number;
  name: string;
  slug: string;
}

export interface Topic {
  id: number;
  module_id: number;
  name: string;
  slug: string;
  description: string;
  difficulty: DifficultyLevel;
  estimated_minutes: number;
  position: number;
  is_published: boolean;
  prerequisites: TopicBrief[];
  lesson_count: number;
  question_count: number;
  status: TopicStatus;
  mastery_score: number;
}

export interface ModuleItem {
  id: number;
  subject_id: number;
  name: string;
  description: string;
  position: number;
  topics: Topic[];
}

export interface SubjectDetail extends Subject {
  modules: ModuleItem[];
}

export interface LessonSummary {
  id: number;
  topic_id: number;
  title: string;
  estimated_minutes: number;
  position: number;
  is_published: boolean;
  source_origin?: string;
}

export interface LessonSection {
  id: number;
  lesson_id: number;
  title: string;
  section_type: string;
  content: string;
  language: string | null;
  position: number;
}

export interface LessonResource {
  id: number;
  lesson_id: number;
  title: string;
  resource_type: string;
  source_name: string;
  url: string;
  description: string;
}

export interface LessonDetail extends LessonSummary {
  introduction: string;
  learning_objectives: string;
  sections: LessonSection[];
  resources: LessonResource[];
  previous_topic_slug: string | null;
  next_topic_slug: string | null;
  subject_slug: string | null;
  topic_slug: string | null;
  topic_name: string | null;
}

export interface QuestionOptionPublic {
  id: number;
  option_text: string;
}

export interface QuestionPublic {
  id: number;
  topic_id: number;
  question_text: string;
  question_type: string;
  difficulty: "easy" | "medium" | "hard";
  marks: number;
  learning_objective: string;
  options: QuestionOptionPublic[];
}

export interface PracticeAttemptResult {
  id: number;
  question_id: number;
  selected_option_id: number | null;
  correct_option_id: number | null;
  is_correct: boolean;
  explanation: string;
  attempted_at: string;
  updated_mastery_score: number;
}

export interface TheoryAttemptResult {
  id: number;
  question_id: number;
  verdict: "correct" | "partially_correct" | "incorrect" | string;
  score: number;
  is_correct: boolean;
  feedback: string;
  model_answer: string;
  attempted_at: string;
  updated_mastery_score: number;
}

export interface AssessmentItem {
  id: number;
  subject_id: number;
  topic_id: number | null;
  title: string;
  description: string;
  duration_minutes: number;
  total_marks: number;
  is_published: boolean;
  question_count: number;
}

export interface AssessmentDetail extends AssessmentItem {
  questions: QuestionPublic[];
}

export interface AssessmentResult {
  attempt_id: number;
  assessment_id: number;
  assessment_title: string;
  score: number;
  max_score: number;
  percentage: number;
  started_at: string;
  submitted_at: string;
  review: {
    question_id: number;
    question_text: string;
    selected_option_id: number | null;
    correct_option_id: number | null;
    is_correct: boolean;
    marks_awarded: number;
    max_marks: number;
    explanation: string;
    options: { id: number; option_text: string; is_correct: boolean }[];
  }[];
}

export interface TodayRecommendation {
  kind: "revise" | "practice" | "learn" | "assessment";
  title: string;
  subtitle: string;
  href: string;
}

export interface TopicProgressItem {
  topic_id: number;
  topic_name: string | null;
  topic_slug: string | null;
  status: TopicStatus;
  completion_percentage: number;
  mastery_score: number;
  last_studied_at: string | null;
}

export interface ProgressOverview {
  total_subjects: number;
  subjects_started: number;
  total_topics: number;
  topics_completed: number;
  topics_in_progress: number;
  topics_needs_revision: number;
  learning_streak_days: number;
  questions_attempted: number;
  questions_correct: number;
  practice_accuracy: number;
  recent_activity: TopicProgressItem[];
  weak_areas: TopicProgressItem[];
  recommended_next: TodayRecommendation | null;
  todays_learning: TodayRecommendation[];
}

export interface SubjectProgress {
  subject_id: number;
  subject_name: string;
  subject_slug: string;
  category: string;
  total_topics: number;
  completed_topics: number;
  in_progress_topics: number;
  needs_revision_topics: number;
  average_mastery: number;
  progress_percentage: number;
}

export interface BookmarkItem {
  id: number;
  topic_id: number | null;
  lesson_id: number | null;
  question_id: number | null;
  created_at: string;
  title: string;
  href: string;
}

