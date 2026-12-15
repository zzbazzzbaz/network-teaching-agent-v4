import type { ConversationDetailRead, ConversationSummaryRead } from '@/types/api'
import { request } from './http'

export const listConversations = (scene?: string) =>
  request<ConversationSummaryRead[]>(
    scene ? `/api/conversations?scene=${encodeURIComponent(scene)}` : '/api/conversations',
  )

export const createConversation = (payload: {
  agent_kind: 'teacher_copilot' | 'student_tutor'
  scene: 'workbench' | 'mistake_fix' | 'textbook_ask' | 'free_chat'
  bound_attempt_id?: string | null
  bound_lesson_id?: string | null
  title?: string | null
}) =>
  request<ConversationDetailRead>('/api/conversations', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const fetchConversation = (conversationId: string) =>
  request<ConversationDetailRead>(`/api/conversations/${conversationId}`)

export const deleteConversation = (conversationId: string) =>
  request<void>(`/api/conversations/${conversationId}`, { method: 'DELETE' })
