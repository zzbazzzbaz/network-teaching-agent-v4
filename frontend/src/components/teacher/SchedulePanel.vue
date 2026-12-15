<script setup lang="ts">
import { BarChart3, Calendar, Edit3, FileText, MapPin, Sparkles } from 'lucide-vue-next'
import { ref } from 'vue'
import { updateLessonSchedule } from '@/api/schedule'
import type { LessonScheduleRead, ScheduleOverviewResponse } from '@/types/api'
import { formatPeriod, formatWeekday } from '@/utils/date'

defineProps<{
  overview: ScheduleOverviewResponse | null
}>()

const emit = defineEmits<{
  refresh: []
  openTask: [lessonNo: number]
  openAnalytics: [lessonNo: number]
  askAgent: [prompt: string]
}>()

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

    <div v-else class="lesson-list">
      <div
        v-for="lesson in overview.lessons"
        :key="lesson.id"
        class="lesson-card card"
        :class="{ 'is-next': lesson.lesson_no === overview.next_lesson_no }"
      >
        <div class="lesson-top">
          <div class="lesson-badges">
            <span class="badge badge-brand">第 {{ lesson.lesson_no }} 讲</span>
            <span class="badge badge-neutral">第 {{ lesson.week_no }} 周</span>
            <span v-if="lesson.lesson_no === overview.next_lesson_no" class="badge badge-warning">
              下一堂课
            </span>
            <span
              v-else-if="lesson.lesson_no === overview.current_lesson_no"
              class="badge badge-success"
            >
              最近一堂
            </span>
          </div>
          <div class="lesson-time">
            <span
              ><Calendar :size="13" /> {{ lesson.lesson_date }} {{ formatWeekday(lesson.weekday) }}
              {{ formatPeriod(lesson.period_code) }}</span
            >
            <span><MapPin :size="13" /> {{ lesson.classroom }}</span>
          </div>
        </div>

        <div class="lesson-content">
          <div class="lesson-chapters">{{ lesson.chapters_summary }}</div>
          <div class="lesson-req">{{ lesson.teaching_requirements }}</div>
        </div>

        <div class="lesson-footer">
          <div class="task-pills">
            <span>
              预习：
              <span class="badge" :class="taskStatusBadge(lesson.preview_status).cls">
                {{ taskStatusBadge(lesson.preview_status).label }}
              </span>
            </span>
            <span>
              复习：
              <span class="badge" :class="taskStatusBadge(lesson.review_status).cls">
                {{ taskStatusBadge(lesson.review_status).label }}
              </span>
            </span>
            <span v-if="lesson.has_briefing" class="badge badge-brand">含课前简报</span>
          </div>

          <div class="lesson-actions">
            <button type="button" class="btn btn-sm" @click="startEdit(lesson)">
              <Edit3 :size="13" />
              调课
            </button>
            <button type="button" class="btn btn-sm" @click="emit('openTask', lesson.lesson_no)">
              <FileText :size="13" />
              任务编辑
            </button>
            <button
              type="button"
              class="btn btn-sm"
              @click="emit('openAnalytics', lesson.lesson_no)"
            >
              <BarChart3 :size="13" />
              学情
            </button>
          </div>
        </div>
      </div>
    </div>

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
            <input v-model="form.lesson_date" type="text" class="input" />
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
  gap: 14px;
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

.lesson-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.lesson-card {
  padding: 14px 16px;
}

.lesson-card.is-next {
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
