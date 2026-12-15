<script setup lang="ts">
import { ArrowRight, Calendar, CheckCircle2, Clock, MapPin } from 'lucide-vue-next'
import { computed, onMounted, ref } from 'vue'
import { fetchStudentTimeline } from '@/api/tasks'
import type { StudentHomeTimelineResponse, StudentTaskSummaryCard } from '@/types/api'
import { formatPeriod, formatRatePercent, formatWeekday } from '@/utils/date'

const loading = ref(true)
const errorMsg = ref('')
const timeline = ref<StudentHomeTimelineResponse | null>(null)

async function load() {
  loading.value = true
  errorMsg.value = ''
  try {
    timeline.value = await fetchStudentTimeline()
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '加载任务列表失败'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})

const groupedLessons = computed(() => {
  if (!timeline.value) return []
  const map = new Map<
    number,
    {
      lessonNo: number
      weekNo: number
      lessonDate: string
      weekday: number
      periodCode: string
      classroom: string
      chaptersSummary: string
      preview?: StudentTaskSummaryCard
      review?: StudentTaskSummaryCard
    }
  >()
  for (const t of timeline.value.tasks) {
    if (!map.has(t.lesson_no)) {
      map.set(t.lesson_no, {
        lessonNo: t.lesson_no,
        weekNo: t.week_no,
        lessonDate: t.lesson_date,
        weekday: t.weekday,
        periodCode: t.period_code,
        classroom: t.classroom,
        chaptersSummary: t.chapters_summary,
      })
    }
    const entry = map.get(t.lesson_no)!
    if (t.kind === 'preview') entry.preview = t
    else entry.review = t
  }
  const rows = Array.from(map.values())
  const focusNo = timeline.value.next_lesson_no ?? timeline.value.current_lesson_no
  rows.sort((a, b) => {
    if (a.lessonNo === focusNo) return -1
    if (b.lessonNo === focusNo) return 1
    return a.lessonNo - b.lessonNo
  })
  return rows
})
</script>

<template>
  <div class="page-container">
    <div class="page-head">
      <div>
        <h2>本周学习任务中心</h2>
        <p>跟随课程真实排课节奏完成课前预习、课后巩固与 AI 导师错题订正通关</p>
      </div>
      <div class="head-links">
        <RouterLink to="/student/mistakes" class="btn btn-sm">查看我的错题本</RouterLink>
        <RouterLink to="/student/textbook" class="btn btn-primary btn-sm">打开教材精读</RouterLink>
      </div>
    </div>

    <div v-if="loading" class="card empty-box">加载中...</div>
    <div v-else-if="errorMsg" class="card err-box">{{ errorMsg }}</div>
    <div v-else-if="groupedLessons.length === 0" class="card empty-box">
      任课教师尚未发布学习任务，请先前往「教材精读」预习或「自由答疑」提问。
    </div>

    <div v-else class="lesson-stack">
      <div
        v-for="item in groupedLessons"
        :key="item.lessonNo"
        class="lesson-group card"
        :class="{ 'is-focus': item.lessonNo === timeline?.next_lesson_no }"
      >
        <div class="group-top">
          <div class="group-badges">
            <span class="badge badge-brand">第 {{ item.lessonNo }} 讲</span>
            <span class="badge badge-neutral">第 {{ item.weekNo }} 周</span>
            <span v-if="item.lessonNo === timeline?.next_lesson_no" class="badge badge-warning">
              当前 / 下一讲
            </span>
          </div>
          <div class="group-time">
            <span>
              <Calendar :size="13" />
              {{ item.lessonDate }} {{ formatWeekday(item.weekday) }}
              {{ formatPeriod(item.periodCode) }}
            </span>
            <span><MapPin :size="13" /> {{ item.classroom }}</span>
          </div>
        </div>

        <h3 class="group-title">{{ item.chaptersSummary }}</h3>

        <div class="cards-pair">
          <div v-if="item.preview" class="task-card">
            <div class="task-head">
              <strong>课前预习</strong>
              <span v-if="!item.preview.submission" class="badge badge-neutral">未开始</span>
              <span
                v-else-if="item.preview.submission.status === 'completed'"
                class="badge badge-success"
              >
                <CheckCircle2 :size="12" /> 已完成 ·
                {{ formatRatePercent(item.preview.submission.total_score_rate) }}
              </span>
              <span v-else class="badge badge-warning">
                <Clock :size="12" /> 待订正 {{ item.preview.submission.pending_mistake_count }} 题
              </span>
            </div>
            <RouterLink :to="`/student/tasks/${item.preview.task_id}`" class="btn btn-sm task-go">
              {{ item.preview.submission ? '查看 / 订正预习' : '开始课前预习' }}
              <ArrowRight :size="14" />
            </RouterLink>
          </div>

          <div v-if="item.review" class="task-card">
            <div class="task-head">
              <strong>课后复习</strong>
              <span v-if="!item.review.submission" class="badge badge-neutral">未开始</span>
              <span
                v-else-if="item.review.submission.status === 'completed'"
                class="badge badge-success"
              >
                <CheckCircle2 :size="12" /> 已全部订正通关
              </span>
              <span v-else class="badge badge-danger">
                已提交 · 待订正 {{ item.review.submission.pending_mistake_count }} 题
              </span>
            </div>
            <RouterLink :to="`/student/tasks/${item.review.task_id}`" class="btn btn-sm task-go">
              {{ item.review.submission ? '查看批改与订正' : '开始课后巩固' }}
              <ArrowRight :size="14" />
            </RouterLink>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-container {
  max-width: 980px;
  margin: 0 auto;
  padding: 20px 16px;
}

.page-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
}

.page-head h2 {
  margin: 0;
  font-size: 20px;
}

.page-head p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--text-muted);
}

.head-links {
  display: flex;
  gap: 8px;
}

.empty-box,
.err-box {
  padding: 28px;
  text-align: center;
}

.err-box {
  color: var(--danger-text);
}

.lesson-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.lesson-group {
  padding: 16px;
}

.lesson-group.is-focus {
  border-color: var(--brand-primary);
  box-shadow: 0 0 0 1px var(--brand-border);
}

.group-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.group-badges,
.group-time {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.group-time {
  color: var(--text-muted);
}

.group-time span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.group-title {
  margin: 10px 0 12px;
  font-size: 16px;
}

.cards-pair {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 10px;
}

.task-card {
  padding: 12px;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-sm);
  background: var(--bg-subtle);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.task-head {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.task-go {
  white-space: nowrap;
}
</style>
