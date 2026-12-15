export type UserRole = 'teacher' | 'student'

export interface UserRead {
  id: string
  username: string
  display_name: string
  role: UserRole
  must_change_password: boolean
  is_active: boolean
  created_at: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user: UserRead
}

export interface PresignUploadResponse {
  file_id: string
  upload_url: string
  oss_key: string
  method: string
  required_headers: Record<string, string>
}

export interface DownloadUrlResponse {
  file_id: string
  original_name: string
  mime_type: string
  download_url: string
}

export interface CourseMetaRead {
  academic_term: string
  course_code: string
  course_name: string
  cohort_label: string
  teacher_name: string
  syllabus_file_id: string | null
  timetable_file_id: string | null
  updated_at: string
}

export interface PreclassBriefing {
  summary_markdown: string
  top_weak_points: string[]
  clustered_questions: string[]
  teaching_suggestions: string[]
  generated_at?: string
}

export interface LessonScheduleRead {
  id: string
  lesson_no: number
  week_no: number
  lesson_date: string
  weekday: number
  period_code: string
  classroom: string
  chapters_summary: string
  teaching_requirements: string
  credit_hours: number
  has_briefing: boolean
  preclass_briefing: PreclassBriefing | null
  preview_task_id: string | null
  preview_status: string | null
  review_task_id: string | null
  review_status: string | null
}

export interface ScheduleOverviewResponse {
  course_meta: CourseMetaRead | null
  current_lesson_no: number | null
  next_lesson_no: number | null
  lessons: LessonScheduleRead[]
}

export interface RubricPoint {
  criterion: string
  weight: number
}

export interface TeacherQuestionRead {
  id: string
  task_id: string
  order_no: number
  question_type: 'single_choice' | 'true_false' | 'short_answer'
  chapter_code: string
  knowledge_tag: string
  stem: string
  options: string[] | null
  correct_answer: string
  explanation: string
  rubric: RubricPoint[] | null
  source_ref: string | null
}

export interface TeacherTaskDetail {
  id: string
  lesson_id: string
  lesson_no: number
  kind: 'preview' | 'review'
  status: 'draft' | 'published'
  guide_markdown: string | null
  deadline_at: string | null
  published_at: string | null
  questions: TeacherQuestionRead[]
}

export interface LessonTasksBundle {
  lesson_no: number
  preview: TeacherTaskDetail | null
  review: TeacherTaskDetail | null
}

export interface StudentSubmissionSummary {
  id: string
  status: 'pending_fix' | 'completed'
  preclass_question: string | null
  objective_score_rate: number
  total_score_rate: number
  pending_mistake_count: number
  submitted_at: string
  completed_at: string | null
}

export interface StudentTaskSummaryCard {
  task_id: string
  lesson_id: string
  lesson_no: number
  week_no: number
  lesson_date: string
  weekday: number
  period_code: string
  classroom: string
  chapters_summary: string
  kind: 'preview' | 'review'
  published_at: string | null
  deadline_at: string | null
  submission: StudentSubmissionSummary | null
}

export interface StudentHomeTimelineResponse {
  current_lesson_no: number | null
  next_lesson_no: number | null
  tasks: StudentTaskSummaryCard[]
}

export interface StudentQuestionItem {
  id: string
  order_no: number
  question_type: 'single_choice' | 'true_false' | 'short_answer'
  chapter_code: string
  knowledge_tag: string
  stem: string
  options: string[] | null
  attempt_id?: string
  correct_answer?: string
  explanation?: string
  rubric?: RubricPoint[] | null
  answer_text?: string
  answer_image_file_ids?: string[]
  answer_image_urls?: string[]
  verdict?: string
  score_rate?: number
  ai_feedback?: string
  mistake_status?: 'none' | 'pending_fix' | 'resolved'
}

export interface StudentTaskDetail {
  task_id: string
  lesson_no: number
  week_no: number
  lesson_date: string
  chapters_summary: string
  teaching_requirements: string
  kind: 'preview' | 'review'
  guide_markdown: string | null
  deadline_at: string | null
  published_at: string | null
  submission: StudentSubmissionSummary | null
  questions: StudentQuestionItem[]
}

export interface MistakeItemRead {
  attempt_id: string
  source_kind: string
  submission_id: string | null
  chapter_code: string
  knowledge_tag: string
  question_type: string
  lesson_no: number | null
  stem: string
  options: string[] | null
  correct_answer: string
  explanation: string
  rubric: RubricPoint[] | null
  answer_text: string
  answer_image_file_ids: string[]
  answer_image_urls: string[]
  verdict: string
  score_rate: number
  ai_feedback: string
  mistake_status: 'none' | 'pending_fix' | 'resolved'
  created_at: string
  resolved_at: string | null
}

export interface QuizAnswerResponse {
  attempt_id: string
  is_correct: boolean
  verdict: string
  correct_answer: string
  explanation: string
  ai_feedback: string
  mistake_status: string
}

export interface ConversationSummaryRead {
  id: string
  agent_kind: 'teacher_copilot' | 'student_tutor'
  scene: 'workbench' | 'mistake_fix' | 'textbook_ask' | 'free_chat'
  bound_attempt_id: string | null
  bound_lesson_id: string | null
  title: string
  created_at: string
  updated_at: string
}

export interface ConversationDetailRead extends ConversationSummaryRead {
  ui_messages: any[]
}

export interface TaskMetricSummary {
  task_id: string
  status: string
  question_count: number
  submitted_count: number
  completed_count: number
  submission_rate: number
  completion_rate: number
  avg_score_rate: number
}

export interface LessonAnalyticsRow {
  lesson_no: number
  week_no: number
  lesson_date: string
  chapters_summary: string
  has_briefing: boolean
  preview: TaskMetricSummary | null
  review: TaskMetricSummary | null
}

export interface AnalyticsOverviewResponse {
  active_student_count: number
  lessons: LessonAnalyticsRow[]
}

export interface QuestionStatItem {
  question_id: string
  order_no: number
  question_type: string
  chapter_code: string
  knowledge_tag: string
  stem: string
  attempt_count: number
  correct_count: number
  accuracy_rate: number
  avg_score_rate: number
  option_distribution: Record<string, number>
}

export interface PreclassQuestionRemark {
  student_id: string
  username: string
  display_name: string
  content: string
  submitted_at: string
}

export interface StudentProgressBrief {
  student_id: string
  username: string
  display_name: string
  submission_status: string | null
  pending_mistake_count: number
  total_score_rate: number | null
}

export interface LessonAnalyticsDetailResponse {
  lesson_no: number
  week_no: number
  lesson_date: string
  chapters_summary: string
  teaching_requirements: string
  active_student_count: number
  preclass_briefing: PreclassBriefing | null
  preview_questions: QuestionStatItem[]
  review_questions: QuestionStatItem[]
  preclass_questions: PreclassQuestionRemark[]
  pending_students: StudentProgressBrief[]
  not_submitted_preview_students: StudentProgressBrief[]
  not_submitted_review_students: StudentProgressBrief[]
}

export interface StudentDetailResponse {
  student_id: string
  username: string
  display_name: string
  is_active: boolean
  submissions: Array<{
    lesson_no: number
    kind: string
    status: string
    total_score_rate: number
    pending_mistake_count: number
    preclass_question: string | null
    submitted_at: string
    completed_at: string | null
  }>
  mistakes: Array<{
    attempt_id: string
    source_kind: string
    chapter_code: string
    knowledge_tag: string
    stem: string
    verdict: string
    mistake_status: string
    answer_text: string
    ai_feedback: string
    created_at: string
  }>
  conversations: Array<{
    conversation_id: string
    scene: string
    title: string
    updated_at: string
    recent_turns: string[]
  }>
}

export interface StudentBatchImportResult {
  created_count: number
  skipped_usernames: string[]
  default_password: string
}

export interface TextbookSectionMeta {
  section_id: string
  section_code: string
  title: string
  chapter: string
  book_pages: number[]
}

export interface TextbookChapter {
  chapter: string
  sections: TextbookSectionMeta[]
}

export interface TextbookSectionDetail extends TextbookSectionMeta {
  content_markdown: string
}

export interface TextbookSearchHit {
  section_id: string
  title: string
  chapter: string
  snippet: string
}
