import type {
  AnalyticsOverviewResponse,
  LessonAnalyticsDetailResponse,
  StudentBatchImportResult,
  StudentDetailResponse,
  UserRead,
} from '@/types/api'
import { request } from './http'

export const fetchAnalyticsOverview = () =>
  request<AnalyticsOverviewResponse>('/api/analytics/overview')

export const fetchLessonAnalytics = (lessonNo: number) =>
  request<LessonAnalyticsDetailResponse>(`/api/analytics/lessons/${lessonNo}`)

export const fetchStudentAnalyticsDetail = (studentId: string) =>
  request<StudentDetailResponse>(`/api/analytics/students/${studentId}`)

export const listStudents = () => request<UserRead[]>('/api/students')

export const importStudents = (students: Array<{ username: string; display_name: string }>) =>
  request<StudentBatchImportResult>('/api/students/import', {
    method: 'POST',
    body: JSON.stringify({ students }),
  })

export const resetStudentPassword = (studentId: string) =>
  request<{ username: string; default_password: string }>(
    `/api/students/${studentId}/reset-password`,
    { method: 'POST' },
  )

export const updateStudentStatus = (studentId: string, isActive: boolean) =>
  request<UserRead>(`/api/students/${studentId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ is_active: isActive }),
  })
