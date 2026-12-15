<script setup lang="ts">
import { Sparkles, UserCheck, X } from 'lucide-vue-next'
import { ref, watch } from 'vue'
import {
  fetchAnalyticsOverview,
  fetchLessonAnalytics,
  fetchStudentAnalyticsDetail,
} from '@/api/analytics'
import MarkdownRenderer from '@/components/chat/MarkdownRenderer.vue'
import type {
  AnalyticsOverviewResponse,
  LessonAnalyticsDetailResponse,
  LessonScheduleRead,
  StudentDetailResponse,
} from '@/types/api'
import { formatRatePercent } from '@/utils/date'

const props = defineProps<{
  lessons: LessonScheduleRead[]
  selectedLessonNo: number
}>()

const emit = defineEmits<{
  'update:selectedLessonNo': [lessonNo: number]
  askAgent: [prompt: string]
}>()

const overview = ref<AnalyticsOverviewResponse | null>(null)
const detail = ref<LessonAnalyticsDetailResponse | null>(null)
const studentDetail = ref<StudentDetailResponse | null>(null)
const loading = ref(false)
const errMsg = ref('')

async function loadAll() {
  loading.value = true
  errMsg.value = ''
  try {
    overview.value = await fetchAnalyticsOverview()
    if (props.selectedLessonNo) {
      detail.value = await fetchLessonAnalytics(props.selectedLessonNo)
    }
  } catch (e) {
    errMsg.value = e instanceof Error ? e.message : '加载学情失败'
  } finally {
    loading.value = false
  }
}

watch(
  () => props.selectedLessonNo,
  () => {
    void loadAll()
  },
  { immediate: true },
)

defineExpose({ reload: loadAll })

async function openStudent(studentId: string) {
  try {
    studentDetail.value = await fetchStudentAnalyticsDetail(studentId)
  } catch (e) {
    errMsg.value = e instanceof Error ? e.message : '读取学生详情失败'
  }
}
</script>

<template>
  <div class="analytics-wrap">
    <div class="card header-card">
      <div>
        <strong>班级活跃学生数：{{ overview?.active_student_count ?? 0 }}</strong>
        <span class="sub-hint"> · 学情指标实时由提交记录与逐题作答动态聚合</span>
      </div>
      <div class="header-actions">
        <select
          class="select lesson-select"
          :value="selectedLessonNo"
          @change="
            emit('update:selectedLessonNo', Number(($event.target as HTMLSelectElement).value))
          "
        >
          <option v-for="l in lessons" :key="l.id" :value="l.lesson_no">
            第 {{ l.lesson_no }} 讲（{{ l.lesson_date }}）
          </option>
        </select>
        <button
          type="button"
          class="btn btn-primary btn-sm"
          @click="
            emit(
              'askAgent',
              `请分析第 ${selectedLessonNo} 讲预习与复习学情数据，生成课前 15 分钟重难点讲评简报并保存`,
            )
          "
        >
          <Sparkles :size="14" />
          生成课前简报
        </button>
      </div>
    </div>

    <div v-if="errMsg" class="err-box">{{ errMsg }}</div>

    <div v-if="overview?.lessons.length" class="card matrix-card">
      <h4>各讲任务执行总览</h4>
      <div class="table-scroll">
        <table class="stats-table">
          <thead>
            <tr>
              <th>讲次</th>
              <th>日期</th>
              <th>预习提交率</th>
              <th>预习平均分</th>
              <th>复习提交率</th>
              <th>错题全通关率</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in overview.lessons"
              :key="row.lesson_no"
              :class="{ 'active-row': row.lesson_no === selectedLessonNo }"
              @click="emit('update:selectedLessonNo', row.lesson_no)"
            >
              <td>第 {{ row.lesson_no }} 讲</td>
              <td>{{ row.lesson_date }}</td>
              <td>{{ row.preview ? formatRatePercent(row.preview.submission_rate) : '—' }}</td>
              <td>{{ row.preview ? formatRatePercent(row.preview.avg_score_rate) : '—' }}</td>
              <td>{{ row.review ? formatRatePercent(row.review.submission_rate) : '—' }}</td>
              <td>{{ row.review ? formatRatePercent(row.review.completion_rate) : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <template v-if="detail">
      <div v-if="detail.preclass_briefing" class="card briefing-card">
        <div class="briefing-title">第 {{ detail.lesson_no }} 讲 · AI 课前教学简报</div>
        <MarkdownRenderer :content="detail.preclass_briefing.summary_markdown" />
        <div class="briefing-cols">
          <div v-if="detail.preclass_briefing.top_weak_points.length">
            <h5>高频薄弱点</h5>
            <ul>
              <li v-for="w in detail.preclass_briefing.top_weak_points" :key="w">{{ w }}</li>
            </ul>
          </div>
          <div v-if="detail.preclass_briefing.teaching_suggestions.length">
            <h5>课堂讲授建议</h5>
            <ul>
              <li v-for="s in detail.preclass_briefing.teaching_suggestions" :key="s">{{ s }}</li>
            </ul>
          </div>
        </div>
      </div>

      <div class="two-col">
        <div class="card sub-card">
          <h4>学生课前疑问汇总（{{ detail.preclass_questions.length }} 条）</h4>
          <div v-if="detail.preclass_questions.length === 0" class="muted-empty">暂无课前疑问</div>
          <div v-for="q in detail.preclass_questions" :key="q.student_id" class="remark-item">
            <button type="button" class="link-btn" @click="openStudent(q.student_id)">
              {{ q.display_name }}（{{ q.username }}）
            </button>
            <p>{{ q.content }}</p>
          </div>
        </div>

        <div class="card sub-card">
          <h4>待订正 / 未提交学生名单</h4>
          <div class="name-group">
            <div class="group-label">
              存在待订正错题（{{ detail.pending_students.length }} 人）：
            </div>
            <div class="chips-wrap">
              <button
                v-for="st in detail.pending_students"
                :key="st.student_id"
                type="button"
                class="student-chip warn-chip"
                @click="openStudent(st.student_id)"
              >
                <UserCheck :size="12" />
                {{ st.display_name }}（余 {{ st.pending_mistake_count }} 题）
              </button>
            </div>
          </div>
          <div class="name-group">
            <div class="group-label">
              未提交预习（{{ detail.not_submitted_preview_students.length }} 人）：
            </div>
            <div class="chips-wrap">
              <button
                v-for="st in detail.not_submitted_preview_students"
                :key="st.student_id"
                type="button"
                class="student-chip"
                @click="openStudent(st.student_id)"
              >
                {{ st.display_name }}
              </button>
            </div>
          </div>
        </div>
      </div>

      <div class="card sub-card">
        <h4>第 {{ detail.lesson_no }} 讲逐题统计</h4>
        <div
          v-for="qs in [...detail.preview_questions, ...detail.review_questions]"
          :key="qs.question_id"
          class="q-stat-row"
        >
          <div class="q-stat-head">
            <span class="badge badge-brand">第 {{ qs.order_no }} 题</span>
            <span class="badge badge-neutral">{{ qs.knowledge_tag }}</span>
            <span class="rate-pill">
              作答 {{ qs.attempt_count }} 人 · 正确率 {{ formatRatePercent(qs.accuracy_rate) }}
            </span>
          </div>
          <div class="q-stat-stem">{{ qs.stem }}</div>
          <div v-if="Object.keys(qs.option_distribution).length" class="dist-row">
            <span v-for="(cnt, opt) in qs.option_distribution" :key="opt" class="dist-chip">
              {{ opt }}: {{ cnt }} 人
            </span>
          </div>
        </div>
      </div>
    </template>

    <div v-if="studentDetail" class="modal-mask" @click.self="studentDetail = null">
      <div class="modal-box card">
        <div class="modal-head">
          <h3>{{ studentDetail.display_name }}（{{ studentDetail.username }}）学情穿透</h3>
          <button type="button" class="btn btn-sm" @click="studentDetail = null">
            <X :size="14" />
          </button>
        </div>
        <div class="modal-scroll">
          <h4>任务提交记录</h4>
          <div v-for="(s, idx) in studentDetail.submissions" :key="idx" class="detail-row">
            <span>第 {{ s.lesson_no }} 讲 {{ s.kind === 'preview' ? '预习' : '复习' }}</span>
            <span>得分率 {{ formatRatePercent(s.total_score_rate) }}</span>
            <span>{{
              s.status === 'completed' ? '已通关' : `待订正 ${s.pending_mistake_count} 题`
            }}</span>
          </div>
          <h4>近期错题（{{ studentDetail.mistakes.length }} 题）</h4>
          <div
            v-for="m in studentDetail.mistakes.slice(0, 6)"
            :key="m.attempt_id"
            class="mistake-mini"
          >
            <div class="mini-head">
              <strong>{{ m.chapter_code }} · {{ m.knowledge_tag }}</strong>
              <span
                class="badge"
                :class="m.mistake_status === 'resolved' ? 'badge-success' : 'badge-warning'"
              >
                {{ m.mistake_status === 'resolved' ? '已订正' : '待订正' }}
              </span>
            </div>
            <div>{{ m.stem }}</div>
          </div>
          <h4>近期伴学对话摘录</h4>
          <div
            v-for="c in studentDetail.conversations.slice(0, 4)"
            :key="c.conversation_id"
            class="mistake-mini"
          >
            <strong>{{ c.title }}</strong>
            <div v-for="(t, tidx) in c.recent_turns" :key="tidx" class="turn-line">{{ t }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.analytics-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.header-card {
  padding: 12px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.sub-hint {
  font-size: 13px;
  color: var(--text-muted);
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.lesson-select {
  width: 220px;
}

.err-box {
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--danger-bg);
  color: var(--danger-text);
}

.matrix-card,
.briefing-card,
.sub-card {
  padding: 14px 16px;
}

.matrix-card h4,
.sub-card h4 {
  margin: 0 0 10px;
}

.table-scroll {
  overflow-x: auto;
}

.stats-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.stats-table th,
.stats-table td {
  border-bottom: 1px solid var(--border-subtle);
  padding: 8px 10px;
  text-align: left;
}

.stats-table tbody tr {
  cursor: pointer;
}

.stats-table tbody tr:hover,
.active-row {
  background: var(--brand-soft);
}

.briefing-card {
  border-color: var(--brand-border);
  background: var(--brand-soft);
}

.briefing-title {
  font-weight: 700;
  margin-bottom: 8px;
  color: var(--brand-primary);
}

.briefing-cols {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 8px;
}

.briefing-cols h5 {
  margin: 0 0 6px;
}

.briefing-cols ul {
  margin: 0;
  padding-left: 18px;
  font-size: 13px;
}

.two-col {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.muted-empty {
  color: var(--text-muted);
  font-size: 13px;
}

.remark-item {
  padding: 8px 0;
  border-bottom: 1px solid var(--border-subtle);
}

.remark-item p {
  margin: 4px 0 0;
  font-size: 13px;
}

.link-btn {
  border: none;
  background: transparent;
  color: var(--brand-primary);
  font-weight: 600;
  cursor: pointer;
  padding: 0;
}

.name-group {
  margin-bottom: 10px;
}

.group-label {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 6px;
}

.chips-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.student-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-subtle);
  background: var(--bg-subtle);
  cursor: pointer;
  font-size: 12px;
}

.warn-chip {
  background: var(--warning-bg);
  border-color: var(--warning-border);
  color: var(--warning-text);
}

.q-stat-row {
  padding: 10px 0;
  border-bottom: 1px solid var(--border-subtle);
}

.q-stat-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.rate-pill {
  font-size: 12px;
  color: var(--text-secondary);
}

.q-stat-stem {
  font-size: 13px;
  margin-bottom: 6px;
}

.dist-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.dist-chip {
  font-size: 12px;
  background: var(--bg-muted);
  padding: 2px 8px;
  border-radius: 4px;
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
  max-width: 680px;
  max-height: 85vh;
  padding: 18px;
  display: flex;
  flex-direction: column;
}

.modal-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.modal-head h3 {
  margin: 0;
}

.modal-scroll {
  overflow-y: auto;
}

.detail-row {
  display: flex;
  justify-content: space-between;
  padding: 6px 0;
  border-bottom: 1px solid var(--border-subtle);
  font-size: 13px;
}

.mistake-mini {
  padding: 8px;
  margin-bottom: 8px;
  background: var(--bg-subtle);
  border-radius: var(--radius-sm);
  font-size: 13px;
}

.mini-head {
  display: flex;
  justify-content: space-between;
  margin-bottom: 4px;
}

.turn-line {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 3px;
}
</style>
