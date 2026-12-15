import type { ConversationDetailRead, MistakeItemRead, QuizAnswerResponse } from '@/types/api'
import { request } from './http'

export const fetchMistakes = (filters?: {
  chapter_code?: string
  question_type?: string
  mistake_status?: string
}) => {
  const params = new URLSearchParams()
  if (filters?.chapter_code) params.set('chapter_code', filters.chapter_code)
  if (filters?.question_type) params.set('question_type', filters.question_type)
  if (filters?.mistake_status) params.set('mistake_status', filters.mistake_status)
  const qs = params.toString()
  return request<MistakeItemRead[]>(`/api/mistakes${qs ? `?${qs}` : ''}`)
}

export const openMistakeTutorSession = (attemptId: string) =>
  request<ConversationDetailRead>(`/api/mistakes/${attemptId}/tutor-session`, {
    method: 'POST',
  })

export const submitChatQuizAnswer = (attemptId: string, answerText: string) =>
  request<QuizAnswerResponse>(`/api/mistakes/quiz/${attemptId}/answer`, {
    method: 'POST',
    body: JSON.stringify({ answer_text: answerText }),
  })
