import type { LessonScheduleRead, ScheduleOverviewResponse } from '@/types/api'
import { request } from './http'

export const fetchScheduleOverview = () => request<ScheduleOverviewResponse>('/api/schedule')

export const updateLessonSchedule = (
  lessonNo: number,
  payload: Partial<
    Pick<
      LessonScheduleRead,
      | 'week_no'
      | 'lesson_date'
      | 'weekday'
      | 'period_code'
      | 'classroom'
      | 'chapters_summary'
      | 'teaching_requirements'
      | 'credit_hours'
    >
  >,
) =>
  request<LessonScheduleRead>(`/api/schedule/lessons/${lessonNo}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
