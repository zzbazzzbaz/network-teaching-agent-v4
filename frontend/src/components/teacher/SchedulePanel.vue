<script setup lang="ts">
import {
  BarChart3,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Edit3,
  FileText,
  MapPin,
  Sparkles,
} from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { updateLessonSchedule } from '@/api/schedule'
import type { LessonScheduleRead, ScheduleOverviewResponse } from '@/types/api'
import { formatPeriod, formatWeekday } from '@/utils/date'

interface CalendarDayCell {
  dateKey: string
  day: number
  inCurrentMonth: boolean
  isToday: boolean
  lessons: LessonScheduleRead[]
}

interface MonthTab {
  year: number
  month: number
  label: string
  count: number
}

const WEEKDAY_HEADERS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']

const props = defineProps<{
  overview: ScheduleOverviewResponse | null
}>()

const emit = defineEmits<{
  refresh: []
  openTask: [lessonNo: number]
  openAnalytics: [lessonNo: number]
  askAgent: [prompt: string]
}>()

const today = new Date()
const todayKey = formatDateKey(today.getFullYear(), today.getMonth(), today.getDate())

const viewYear = ref(today.getFullYear())
const viewMonth = ref(today.getMonth())
const selectedLessonNo = ref<number | null>(null)

const editing = ref<LessonScheduleRead | null>(null)
const form = ref({
  week_no: 1,
  lesson_date: '',
  weekday: 1,
  period_code: '',
  classroom: '',
  chapters_summary: '',
  teaching_requirements: '',
})
const saving = ref(false)
const saveErr = ref('')

function formatDateKey(year: number, monthIndex: number, day: number): string {
  const m = String(monthIndex + 1).padStart(2, '0')
  const d = String(day).padStart(2, '0')
  return `${year}-${m}-${d}`
}

function parseDateParts(dateStr: string): { year: number; month: number; day: number } | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(dateStr)
  if (!match) return null
  return {
    year: Number(match[1]),
    month: Number(match[2]) - 1,
    day: Number(match[3]),
  }
}

const lessonsByDate = computed(() => {
  const map = new Map<string, LessonScheduleRead[]>()
  for (const lesson of props.overview?.lessons || []) {
    const key = lesson.lesson_date.slice(0, 10)
    const list = map.get(key) || []
    list.push(lesson)
    map.set(key, list)
  }
  return map
})

const monthTabs = computed<MonthTab[]>(() => {
  const counts = new Map<string, MonthTab>()
  for (const lesson of props.overview?.lessons || []) {
    const parts = parseDateParts(lesson.lesson_date)
    if (!parts) continue
    const key = `${parts.year}-${parts.month}`
    const existing = counts.get(key)
    if (existing) {
      existing.count += 1
    } else {
      counts.set(key, {
        year: parts.year,
        month: parts.month,
        label: `${parts.month + 1}月`,
        count: 1,
      })
    }
  }
  return Array.from(counts.values()).sort((a, b) => a.year - b.year || a.month - b.month)
})

const calendarCells = computed<CalendarDayCell[]>(() => {
  const year = viewYear.value
  const month = viewMonth.value
  const firstDay = new Date(year, month, 1)
  const startOffset = (firstDay.getDay() + 6) % 7
  const daysInMonth = new Date(year, month + 1, 0).getDate()
  const totalCells = Math.ceil((startOffset + daysInMonth) / 7) * 7
  const cells: CalendarDayCell[] = []

  for (let i = 0; i < totalCells; i += 1) {
    const cellDate = new Date(year, month, 1 - startOffset + i)
    const cy = cellDate.getFullYear()
    const cm = cellDate.getMonth()
    const cd = cellDate.getDate()
    const dateKey = formatDateKey(cy, cm, cd)
    cells.push({
      dateKey,
      day: cd,
      inCurrentMonth: cy === year && cm === month,
      isToday: dateKey === todayKey,
      lessons: lessonsByDate.value.get(dateKey) || [],
    })
  }
  return cells
})

const currentMonthLessonCount = computed(() =>
  calendarCells.value.filter((c) => c.inCurrentMonth).reduce((sum, c) => sum + c.lessons.length, 0),
)

const selectedLesson = computed<LessonScheduleRead | null>(() => {
  const lessons = props.overview?.lessons || []
  if (lessons.length === 0) return null
  if (selectedLessonNo.value !== null) {
    const found = lessons.find((l) => l.lesson_no === selectedLessonNo.value)
    if (found) return found
  }
  const focusNo = props.overview?.next_lesson_no ?? props.overview?.current_lesson_no
  if (focusNo != null) {
    const focused = lessons.find((l) => l.lesson_no === focusNo)
    if (focused) return focused
  }
  return lessons[0]
})

function focusLesson(lesson: LessonScheduleRead) {
  selectedLessonNo.value = lesson.lesson_no
  const parts = parseDateParts(lesson.lesson_date)
  if (parts) {
    viewYear.value = parts.year
    viewMonth.value = parts.month
  }
}

function jumpToNextLesson() {
  const lessons = props.overview?.lessons || []
  if (lessons.length === 0) return
  const targetNo = props.overview?.next_lesson_no ?? props.overview?.current_lesson_no
  const target = lessons.find((l) => l.lesson_no === targetNo) || lessons[0]
  focusLesson(target)
}

function jumpToMonth(year: number, month: number) {
  viewYear.value = year
  viewMonth.value = month
}

function shiftMonth(delta: number) {
  const next = new Date(viewYear.value, viewMonth.value + delta, 1)
  viewYear.value = next.getFullYear()
  viewMonth.value = next.getMonth()
}

watch(
  () => props.overview,
  (val) => {
    const lessons = val?.lessons || []
    if (lessons.length === 0) {
      selectedLessonNo.value = null
      return
    }
    const existing = lessons.find((l) => l.lesson_no === selectedLessonNo.value)
    if (existing) {
      return
    }
    const focusNo = val?.next_lesson_no ?? val?.current_lesson_no
    const target = lessons.find((l) => l.lesson_no === focusNo) || lessons[0]
    focusLesson(target)
  },
  { immediate: true },
)

function startEdit(lesson: LessonScheduleRead) {
  editing.value = lesson
  form.value = {
    week_no: lesson.week_no,
    lesson_date: lesson.lesson_date,
    weekday: lesson.weekday,
    period_code: lesson.period_code,
    classroom: lesson.classroom,
    chapters_summary: lesson.chapters_summary,
    teaching_requirements: lesson.teaching_requirements,
  }
  saveErr.value = ''
}

async function submitEdit() {
  if (!editing.value) return
  saving.value = true
  saveErr.value = ''
  try {
    await updateLessonSchedule(editing.value.lesson_no, form.value)
    editing.value = null
    emit('refresh')
  } catch (e) {
    saveErr.value = e instanceof Error ? e.message : '保存失败'
  } finally {
    saving.value = false
  }
}

function taskStatusBadge(status: string | null) {
  if (status === 'published') return { label: '已发布', cls: 'badge-success' }
  if (status === 'draft') return { label: '草稿', cls: 'badge-warning' }
  return { label: '未生成', cls: 'badge-neutral' }
}

function statusDotClass(status: string | null) {
  if (status === 'published') return 'dot-success'
  if (status === 'draft') return 'dot-warning'
  return 'dot-neutral'
}
</script>

<template>
  <div class="panel-wrap">
    <div v-if="overview?.course_meta" class="meta-banner card">
      <div>
        <div class="meta-title">
          {{ overview.course_meta.course_name }}（{{ overview.course_meta.academic_term }}）
        </div>
        <div class="meta-sub">
          开课编号：{{ overview.course_meta.course_code }} · 教学班：{{
            overview.course_meta.cohort_label
          }}
          · 主讲：{{ overview.course_meta.teacher_name }}
        </div>
      </div>
      <span class="badge badge-brand">共 {{ overview.lessons.length }} 讲理论课</span>
    </div>

    <div v-if="!overview || overview.lessons.length === 0" class="empty-card card">
      <h3>尚未建立课程教学日程</h3>
      <p>
        请在左侧教研助教对话框上传 <strong>课表 (.xlsx)</strong> 与
        <strong>授课计划 (.docx)</strong>，助教将自动识别开课编号并为您对齐生成 16 讲理论课排课。
      </p>
      <button
        type="button"
        class="btn btn-primary btn-sm"
        @click="emit('askAgent', '请帮我解析已上传的课表和授课计划')"
      >
        <Sparkles :size="14" />
        让助教解析已传文件
      </button>
    </div>

    <template v-else>
      <div class="calendar-card card">
        <div class="calendar-toolbar">
          <div class="month-nav">
            <button
              type="button"
              class="btn btn-sm icon-btn"
              aria-label="上一月"
              @click="shiftMonth(-1)"
            >
              <ChevronLeft :size="15" />
            </button>
            <span class="month-title">{{ viewYear }} 年 {{ viewMonth + 1 }} 月</span>
            <button
              type="button"
              class="btn btn-sm icon-btn"
              aria-label="下一月"
              @click="shiftMonth(1)"
            >
              <ChevronRight :size="15" />
            </button>
            <span class="month-count">本月 {{ currentMonthLessonCount }} 讲</span>
          </div>

          <div class="month-shortcuts">
            <button
              v-for="tab in monthTabs"
              :key="`${tab.year}-${tab.month}`"
              type="button"
              class="month-pill"
              :class="{ active: tab.year === viewYear && tab.month === viewMonth }"
              @click="jumpToMonth(tab.year, tab.month)"
            >
              {{ tab.label }}
              <span class="pill-count">{{ tab.count }}</span>
            </button>
            <button type="button" class="btn btn-sm" @click="jumpToNextLesson">定位下一堂</button>
          </div>
        </div>

        <div class="calendar-weekdays">
          <div v-for="wd in WEEKDAY_HEADERS" :key="wd" class="weekday-cell">{{ wd }}</div>
        </div>

        <div class="calendar-grid">
          <div
            v-for="cell in calendarCells"
            :key="cell.dateKey"
            class="day-cell"
            :class="{
              'is-other-month': !cell.inCurrentMonth,
              'is-today': cell.isToday,
              'has-lesson': cell.lessons.length > 0,
            }"
          >
            <div class="day-header">
              <span class="day-num" :class="{ 'today-badge': cell.isToday }">{{ cell.day }}</span>
              <span v-if="cell.lessons.length > 0" class="week-tag">
                第{{ cell.lessons[0].week_no }}周
              </span>
            </div>

            <div class="day-events">
              <button
                v-for="lesson in cell.lessons"
                :key="lesson.id"
                type="button"
                class="lesson-event"
                :class="{
                  'is-selected': selectedLesson?.lesson_no === lesson.lesson_no,
                  'is-next': lesson.lesson_no === overview.next_lesson_no,
                }"
                @click="focusLesson(lesson)"
              >
                <div class="event-top">
                  <span class="event-no">第{{ lesson.lesson_no }}讲</span>
                  <span class="event-period">{{ formatPeriod(lesson.period_code) }}</span>
                </div>
                <div class="event-summary">{{ lesson.chapters_summary }}</div>
                <div class="event-dots">
                  <span
                    class="dot-item"
                    :title="`预习：${taskStatusBadge(lesson.preview_status).label}`"
                  >
                    <i class="status-dot" :class="statusDotClass(lesson.preview_status)" />预
                  </span>
                  <span
                    class="dot-item"
                    :title="`复习：${taskStatusBadge(lesson.review_status).label}`"
                  >
                    <i class="status-dot" :class="statusDotClass(lesson.review_status)" />复
                  </span>
                  <span v-if="lesson.lesson_no === overview.next_lesson_no" class="next-flag">
                    下一堂
                  </span>
                </div>
              </button>
            </div>
          </div>
        </div>
      </div>

      <div
        v-if="selectedLesson"
        class="detail-card card"
        :class="{ 'is-next': selectedLesson.lesson_no === overview.next_lesson_no }"
      >
        <div class="lesson-top">
          <div class="lesson-badges">
            <span class="badge badge-brand">第 {{ selectedLesson.lesson_no }} 讲</span>
            <span class="badge badge-neutral">第 {{ selectedLesson.week_no }} 周</span>
            <span
              v-if="selectedLesson.lesson_no === overview.next_lesson_no"
              class="badge badge-warning"
            >
              下一堂课
            </span>
            <span
              v-else-if="selectedLesson.lesson_no === overview.current_lesson_no"
              class="badge badge-success"
            >
              最近一堂
            </span>
          </div>
          <div class="lesson-time">
            <span>
              <Calendar :size="13" /> {{ selectedLesson.lesson_date }}
              {{ formatWeekday(selectedLesson.weekday) }}
              {{ formatPeriod(selectedLesson.period_code) }}
            </span>
            <span><MapPin :size="13" /> {{ selectedLesson.classroom }}</span>
          </div>
        </div>

        <div class="lesson-content">
          <div class="lesson-chapters">{{ selectedLesson.chapters_summary }}</div>
          <div class="lesson-req">{{ selectedLesson.teaching_requirements }}</div>
        </div>

        <div class="lesson-footer">
          <div class="task-pills">
            <span>
              预习：
              <span class="badge" :class="taskStatusBadge(selectedLesson.preview_status).cls">
                {{ taskStatusBadge(selectedLesson.preview_status).label }}
              </span>
            </span>
            <span>
              复习：
              <span class="badge" :class="taskStatusBadge(selectedLesson.review_status).cls">
                {{ taskStatusBadge(selectedLesson.review_status).label }}
              </span>
            </span>
            <span v-if="selectedLesson.has_briefing" class="badge badge-brand">含课前简报</span>
          </div>

          <div class="lesson-actions">
            <button type="button" class="btn btn-sm" @click="startEdit(selectedLesson)">
              <Edit3 :size="13" />
              调课
            </button>
            <button
              type="button"
              class="btn btn-sm"
              @click="emit('openTask', selectedLesson.lesson_no)"
            >
              <FileText :size="13" />
              任务编辑
            </button>
            <button
              type="button"
              class="btn btn-sm"
              @click="emit('openAnalytics', selectedLesson.lesson_no)"
            >
              <BarChart3 :size="13" />
              学情
            </button>
          </div>
        </div>
      </div>
    </template>

    <div v-if="editing" class="modal-mask" @click.self="editing = null">
      <div class="modal-box card">
        <h3>编辑第 {{ editing.lesson_no }} 讲安排</h3>
        <div class="form-grid">
          <label>
            <span>周次</span>
            <input v-model.number="form.week_no" type="number" class="input" min="1" max="30" />
          </label>
          <label>
            <span>日期</span>
            <input v-model="form.lesson_date" type="date" class="input" />
          </label>
          <label>
            <span>星期 (1-7)</span>
            <input v-model.number="form.weekday" type="number" class="input" min="1" max="7" />
          </label>
          <label>
            <span>节次</span>
            <input v-model="form.period_code" type="text" class="input" />
          </label>
          <label class="full-span">
            <span>教室</span>
            <input v-model="form.classroom" type="text" class="input" />
          </label>
          <label class="full-span">
            <span>授课章节摘要</span>
            <textarea v-model="form.chapters_summary" class="textarea" rows="2" />
          </label>
          <label class="full-span">
            <span>教学要求</span>
            <textarea v-model="form.teaching_requirements" class="textarea" rows="3" />
          </label>
        </div>
        <div v-if="saveErr" class="err-txt">{{ saveErr }}</div>
        <div class="modal-actions">
          <button type="button" class="btn" @click="editing = null">取消</button>
          <button type="button" class="btn btn-primary" :disabled="saving" @click="submitEdit">
            {{ saving ? '保存中...' : '保存修改' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.panel-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.meta-banner {
  padding: 14px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.meta-title {
  font-size: 16px;
  font-weight: 600;
}

.meta-sub {
  font-size: 13px;
  color: var(--text-muted);
  margin-top: 4px;
}

.empty-card {
  padding: 28px;
  text-align: center;
}

.empty-card h3 {
  margin: 0 0 8px;
}

.empty-card p {
  color: var(--text-secondary);
  margin: 0 0 14px;
}

.calendar-card {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.calendar-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.month-nav {
  display: flex;
  align-items: center;
  gap: 8px;
}

.icon-btn {
  padding: 5px 7px;
}

.month-title {
  font-size: 15px;
  font-weight: 700;
  min-width: 96px;
  text-align: center;
}

.month-count {
  font-size: 12px;
  color: var(--text-muted);
  margin-left: 4px;
}

.month-shortcuts {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.month-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  color: var(--text-secondary);
  font-size: 12px;
  cursor: pointer;
  transition:
    background-color 0.15s,
    border-color 0.15s,
    color 0.15s;
}

.month-pill:hover {
  background: var(--bg-subtle);
}

.month-pill.active {
  background: var(--brand-soft);
  border-color: var(--brand-border);
  color: var(--brand-primary);
  font-weight: 600;
}

.pill-count {
  font-size: 11px;
  opacity: 0.8;
}

.calendar-weekdays {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 4px;
}

.weekday-cell {
  text-align: center;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-muted);
  padding: 4px 0;
}

.calendar-grid {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 4px;
}

.day-cell {
  min-height: 98px;
  padding: 6px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-subtle);
  background: var(--bg-surface);
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.day-cell.is-other-month {
  background: var(--bg-subtle);
  opacity: 0.52;
}

.day-cell.has-lesson {
  background: #fcfdff;
}

.day-cell.is-today {
  border-color: var(--brand-border);
}

.day-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 4px;
}

.day-num {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-secondary);
  line-height: 1;
}

.day-num.today-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--brand-primary);
  color: #ffffff;
}

.week-tag {
  font-size: 10px;
  color: var(--text-muted);
  background: var(--bg-muted);
  padding: 1px 5px;
  border-radius: 999px;
  white-space: nowrap;
}

.day-events {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
}

.lesson-event {
  width: 100%;
  text-align: left;
  padding: 5px 6px;
  border-radius: 6px;
  border: 1px solid var(--brand-border);
  background: var(--brand-soft);
  color: var(--text-primary);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 3px;
  transition:
    border-color 0.15s,
    box-shadow 0.15s,
    background-color 0.15s;
}

.lesson-event:hover {
  border-color: var(--brand-primary);
}

.lesson-event.is-selected {
  border-color: var(--brand-primary);
  box-shadow: 0 0 0 2px var(--brand-border);
  background: #eff6ff;
}

.lesson-event.is-next {
  border-color: #d97706;
  background: #fffbeb;
}

.lesson-event.is-next.is-selected {
  box-shadow: 0 0 0 2px #fde68a;
}

.event-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 4px;
}

.event-no {
  font-size: 11px;
  font-weight: 700;
  color: var(--brand-primary);
}

.lesson-event.is-next .event-no {
  color: #b45309;
}

.event-period {
  font-size: 10px;
  color: var(--text-muted);
  white-space: nowrap;
}

.event-summary {
  font-size: 11px;
  line-height: 1.35;
  color: var(--text-primary);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.event-dots {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 10px;
  color: var(--text-secondary);
}

.dot-item {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

.status-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 999px;
}

.dot-success {
  background: #16a34a;
}

.dot-warning {
  background: #d97706;
}

.dot-neutral {
  background: #94a3b8;
}

.next-flag {
  margin-left: auto;
  font-size: 10px;
  font-weight: 600;
  color: #b45309;
}

.detail-card {
  padding: 14px 16px;
}

.detail-card.is-next {
  border-color: var(--brand-primary);
  box-shadow: 0 0 0 1px var(--brand-border);
}

.lesson-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.lesson-badges,
.lesson-time {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.lesson-time {
  font-size: 13px;
  color: var(--text-secondary);
}

.lesson-time span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.lesson-content {
  margin: 10px 0;
}

.lesson-chapters {
  font-weight: 600;
  margin-bottom: 4px;
}

.lesson-req {
  font-size: 13px;
  color: var(--text-secondary);
  line-height: 1.55;
}

.lesson-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--border-subtle);
}

.task-pills,
.lesson-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 13px;
}

.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  z-index: 40;
}

.modal-box {
  width: 100%;
  max-width: 560px;
  padding: 20px;
}

.modal-box h3 {
  margin: 0 0 14px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.form-grid label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
  color: var(--text-secondary);
}

.full-span {
  grid-column: 1 / -1;
}

.modal-actions {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.err-txt {
  color: var(--danger-text);
  font-size: 13px;
  margin-top: 8px;
}
</style>
