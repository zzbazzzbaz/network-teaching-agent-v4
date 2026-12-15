import type {
  LessonTasksBundle,
  RubricPoint,
  StudentHomeTimelineResponse,
  StudentTaskDetail,
  TeacherTaskDetail,
} from '@/types/api'
import { request } from './http'

export interface TaskQuestionUpsertPayload {
  id?: string | null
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

export const fetchTeacherLessonTasks = (lessonNo: number) =>
  request<LessonTasksBundle>(`/api/tasks/teacher/lessons/${lessonNo}`)

export const saveTeacherTask = (
  lessonNo: number,
  kind: 'preview' | 'review',
  payload: {
    guide_markdown?: string | null
    deadline_at?: string | null
    questions?: TaskQuestionUpsertPayload[] | null
  },
) =>
  request<TeacherTaskDetail>(`/api/tasks/teacher/lessons/${lessonNo}/${kind}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })

export const publishTeacherTask = (
  lessonNo: number,
  kind: 'preview' | 'review',
  published: boolean,
) =>
  request<TeacherTaskDetail>(`/api/tasks/teacher/lessons/${lessonNo}/${kind}/publish`, {
    method: 'POST',
    body: JSON.stringify({ published }),
  })

export const deleteTeacherQuestion = (questionId: string) =>
  request<void>(`/api/tasks/teacher/questions/${questionId}`, { method: 'DELETE' })

export const fetchStudentTimeline = () => request<StudentHomeTimelineResponse>('/api/tasks/student')

export const fetchStudentTaskDetail = (taskId: string) =>
  request<StudentTaskDetail>(`/api/tasks/student/${taskId}`)

export const submitStudentTask = (
  taskId: string,
  payload: {
    preclass_question: string | null
    answers: Array<{
      question_id: string
      answer_text: string
      answer_image_file_ids: string[]
    }>
  },
) =>
  request<StudentTaskDetail>(`/api/tasks/student/${taskId}/submit`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
