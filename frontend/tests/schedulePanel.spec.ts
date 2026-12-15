import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import SchedulePanel from '@/components/teacher/SchedulePanel.vue'
import type { ScheduleOverviewResponse } from '@/types/api'

const sampleOverview: ScheduleOverviewResponse = {
  course_meta: {
    academic_term: '2026-2027-1',
    course_code: '11183491',
    course_name: '计算机网络原理',
    cohort_label: '计科202401/402/403',
    teacher_name: '张老师',
    syllabus_file_id: null,
    timetable_file_id: null,
    updated_at: '2026-09-01T00:00:00Z',
  },
  current_lesson_no: 1,
  next_lesson_no: 2,
  lessons: [
    {
      id: 'l1',
      lesson_no: 1,
      week_no: 1,
      lesson_date: '2026-09-07',
      weekday: 1,
      period_code: '0304',
      classroom: 'A101',
      chapters_summary: '第1章 概述',
      teaching_requirements: '掌握体系结构与性能指标',
      credit_hours: 2,
      has_briefing: false,
      preclass_briefing: null,
      preview_task_id: 't1',
      preview_status: 'published',
      review_task_id: null,
      review_status: null,
    },
    {
      id: 'l2',
      lesson_no: 2,
      week_no: 5,
      lesson_date: '2026-10-12',
      weekday: 1,
      period_code: '0304',
      classroom: 'A101',
      chapters_summary: '第2章 物理层',
      teaching_requirements: '理解奈氏准则与香农公式',
      credit_hours: 2,
      has_briefing: true,
      preclass_briefing: null,
      preview_task_id: 't2',
      preview_status: 'draft',
      review_task_id: null,
      review_status: null,
    },
  ],
}

describe('SchedulePanel calendar view', () => {
  it('focuses next_lesson_no month and supports month switching and event selection', async () => {
    const wrapper = mount(SchedulePanel, {
      props: { overview: sampleOverview },
    })

    expect(wrapper.find('.month-title').text()).toBe('2026 年 10 月')
    expect(wrapper.find('.detail-card .lesson-chapters').text()).toBe('第2章 物理层')

    const sepPill = wrapper.findAll('.month-pill').find((btn) => btn.text().includes('9月'))
    expect(sepPill).toBeDefined()
    await sepPill!.trigger('click')

    expect(wrapper.find('.month-title').text()).toBe('2026 年 9 月')
    const sepEvent = wrapper.find('.lesson-event')
    expect(sepEvent.text()).toContain('第1讲')
    await sepEvent.trigger('click')

    expect(wrapper.find('.detail-card .lesson-chapters').text()).toBe('第1章 概述')

    const taskBtn = wrapper
      .findAll('.detail-card .lesson-actions button')
      .find((b) => b.text().includes('任务编辑'))
    expect(taskBtn).toBeDefined()
    await taskBtn!.trigger('click')
    expect(wrapper.emitted('openTask')).toEqual([[1]])
  })
})
