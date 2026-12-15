<script setup lang="ts">
import { ArrowLeft, CheckCircle2, MessageSquare, Send, X } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { getFileDownloadUrl } from '@/api/files'
import { fetchStudentTaskDetail, submitStudentTask } from '@/api/tasks'
import MarkdownRenderer from '@/components/chat/MarkdownRenderer.vue'
import OssUploader, { type UploadedItem } from '@/components/common/OssUploader.vue'
import MistakeTutorDrawer from '@/components/student/MistakeTutorDrawer.vue'
import type { StudentQuestionItem, StudentTaskDetail } from '@/types/api'
import { formatRatePercent } from '@/utils/date'

const route = useRoute()
const taskId = String(route.params.taskId)

const loading = ref(true)
const submitting = ref(false)
const errorMsg = ref('')
const detail = ref<StudentTaskDetail | null>(null)

const answerTexts = ref<Record<string, string>>({})
const answerImages = ref<Record<string, Array<UploadedItem & { previewUrl?: string }>>>({})
const preclassQuestion = ref('')

const drawerAttemptId = ref<string | null>(null)
const drawerTitle = ref('')

async function load() {
  loading.value = true
  errorMsg.value = ''
  try {
    const res = await fetchStudentTaskDetail(taskId)
    detail.value = res
    if (!res.submission) {
      for (const q of res.questions) {
        if (!(q.id in answerTexts.value)) answerTexts.value[q.id] = ''
        if (!(q.id in answerImages.value)) answerImages.value[q.id] = []
      }
    }
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '加载任务失败'
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})

async function onImageUploaded(qid: string, item: UploadedItem) {
  let previewUrl: string | undefined
  try {
    const dl = await getFileDownloadUrl(item.fileId)
    previewUrl = dl.download_url
  } catch {
    previewUrl = undefined
  }
  answerImages.value[qid] = [...(answerImages.value[qid] || []), { ...item, previewUrl }]
}

function removeImg(qid: string, idx: number) {
  answerImages.value[qid]?.splice(idx, 1)
}

async function handleSubmit() {
  if (!detail.value || detail.value.submission || submitting.value) return
  submitting.value = true
  errorMsg.value = ''
  try {
    detail.value = await submitStudentTask(taskId, {
      preclass_question: preclassQuestion.value.trim() || null,
      answers: detail.value.questions.map((q) => ({
        question_id: q.id,
        answer_text: answerTexts.value[q.id] || '',
        answer_image_file_ids: (answerImages.value[q.id] || []).map((i) => i.fileId),
      })),
    })
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '提交失败'
  } finally {
    submitting.value = false
  }
}

function openTutor(q: StudentQuestionItem) {
  if (!q.attempt_id) return
  drawerAttemptId.value = q.attempt_id
  drawerTitle.value = `第 ${q.order_no} 题 · ${q.knowledge_tag}`
}
</script>

<template>
  <div class="attempt-page">
    <div class="top-nav">
      <RouterLink to="/student" class="btn btn-sm">
        <ArrowLeft :size="14" />
        返回任务中心
      </RouterLink>
      <RouterLink to="/student/textbook" class="btn btn-sm">查阅谢希仁教材</RouterLink>
    </div>

    <div v-if="loading" class="card state-box">加载中...</div>
    <div v-else-if="errorMsg && !detail" class="card err-box">{{ errorMsg }}</div>

    <template v-else-if="detail">
      <div class="card hero-card">
        <div class="hero-badges">
          <span class="badge badge-brand">第 {{ detail.lesson_no }} 讲</span>
          <span class="badge badge-neutral">
            {{ detail.kind === 'preview' ? '课前预习' : '课后复习' }}
          </span>
          <span v-if="detail.submission?.status === 'completed'" class="badge badge-success">
            <CheckCircle2 :size="12" /> 已全部订正通关 · 得分率
            {{ formatRatePercent(detail.submission.total_score_rate) }}
          </span>
          <span v-else-if="detail.submission" class="badge badge-danger">
            得分率 {{ formatRatePercent(detail.submission.total_score_rate) }} · 待订正
            {{ detail.submission.pending_mistake_count }} 题
          </span>
        </div>
        <h2>{{ detail.chapters_summary }}</h2>
        <p class="req-text">教学要求：{{ detail.teaching_requirements }}</p>
      </div>

      <div v-if="detail.guide_markdown" class="card guide-card">
        <h3>本节预习导读与知识脉络</h3>
        <MarkdownRenderer :content="detail.guide_markdown" />
      </div>

      <div class="questions-list">
        <div v-for="q in detail.questions" :key="q.id" class="card q-item">
          <div class="q-head">
            <span class="badge badge-brand">第 {{ q.order_no }} 题</span>
            <span class="badge badge-neutral">{{ q.chapter_code }} · {{ q.knowledge_tag }}</span>
            <template v-if="detail.submission">
              <span
                class="badge"
                :class="
                  q.verdict === 'correct'
                    ? 'badge-success'
                    : q.verdict === 'partial'
                      ? 'badge-warning'
                      : 'badge-danger'
                "
              >
                {{
                  q.verdict === 'correct' ? '正确' : q.verdict === 'partial' ? '部分正确' : '错误'
                }}
                （{{ formatRatePercent(q.score_rate) }}）
              </span>
              <span v-if="q.mistake_status === 'resolved'" class="badge badge-success">
                已苏格拉底订正
              </span>
            </template>
          </div>

          <div class="q-stem">
            <MarkdownRenderer :content="q.stem" />
          </div>

          <template v-if="!detail.submission">
            <div v-if="q.options" class="opts-col">
              <label v-for="opt in q.options" :key="opt" class="opt-item">
                <input v-model="answerTexts[q.id]" type="radio" :name="`q-${q.id}`" :value="opt" />
                <span>{{ opt }}</span>
              </label>
            </div>
            <div v-else class="subj-box">
              <textarea
                v-model="answerTexts[q.id]"
                class="textarea"
                rows="4"
                placeholder="输入解题过程与答案，也可拍照上传手写演算照片..."
              />
              <div class="img-upload-bar">
                <OssUploader
                  purpose="answer_image"
                  accept=".jpg,.jpeg,.png,.webp"
                  label="上传手写解题照片"
                  @uploaded="(item) => onImageUploaded(q.id, item)"
                  @error="(m) => (errorMsg = m)"
                />
              </div>
              <div v-if="answerImages[q.id]?.length" class="thumb-grid">
                <div v-for="(img, idx) in answerImages[q.id]" :key="img.fileId" class="thumb-card">
                  <img v-if="img.previewUrl" :src="img.previewUrl" :alt="img.filename" />
                  <span v-else>{{ img.filename }}</span>
                  <button type="button" class="remove-img" @click="removeImg(q.id, idx)">
                    <X :size="12" />
                  </button>
                </div>
              </div>
            </div>
          </template>

          <template v-else>
            <div class="graded-panel">
              <div><strong>我的作答：</strong>{{ q.answer_text || '（无文字）' }}</div>
              <div v-if="q.answer_image_urls?.length" class="thumb-grid">
                <img
                  v-for="(u, uidx) in q.answer_image_urls"
                  :key="uidx"
                  :src="u"
                  class="submitted-img"
                  alt="手写作答"
                />
              </div>
              <div class="ans-std"><strong>参考答案：</strong>{{ q.correct_answer }}</div>
              <div class="feedback-box">
                <strong>批改反馈与解析：</strong>
                <MarkdownRenderer :content="q.ai_feedback || q.explanation || ''" />
              </div>

              <div v-if="q.mistake_status === 'pending_fix'" class="tutor-cta">
                <button type="button" class="btn btn-primary btn-sm" @click="openTutor(q)">
                  <MessageSquare :size="14" />
                  找 AI 导师苏格拉底订正（完成后解锁通关）
                </button>
              </div>
            </div>
          </template>
        </div>
      </div>

      <div v-if="!detail.submission" class="card submit-bar">
        <div v-if="detail.kind === 'preview'" class="preclass-box">
          <label>
            <span>课前疑问（选填：预习完本节，你最困惑的一个点是什么？）</span>
            <textarea
              v-model="preclassQuestion"
              class="textarea"
              rows="2"
              placeholder="老师将在课前简报中汇总并重点讲解..."
            />
          </label>
        </div>
        <div v-if="errorMsg" class="err-inline">{{ errorMsg }}</div>
        <button type="button" class="btn btn-primary" :disabled="submitting" @click="handleSubmit">
          <Send :size="15" />
          {{ submitting ? '正在批改并保存...' : '提交作答' }}
        </button>
      </div>
    </template>

    <MistakeTutorDrawer
      :attempt-id="drawerAttemptId"
      :question-title="drawerTitle"
      @close="drawerAttemptId = null"
      @resolved="load"
    />
  </div>
</template>

<style scoped>
.attempt-page {
  max-width: 880px;
  margin: 0 auto;
  padding: 20px 16px 40px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.top-nav {
  display: flex;
  justify-content: space-between;
}

.state-box,
.err-box {
  padding: 28px;
  text-align: center;
}

.hero-card,
.guide-card,
.q-item,
.submit-bar {
  padding: 16px 18px;
}

.hero-badges {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.hero-card h2 {
  margin: 0 0 6px;
}

.req-text {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
}

.guide-card h3 {
  margin: 0 0 8px;
}

.questions-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.q-head {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}

.opts-col {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 8px;
}

.opt-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.subj-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}

.thumb-grid {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 6px;
}

.thumb-card {
  position: relative;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-sm);
  padding: 4px;
}

.thumb-card img,
.submitted-img {
  max-height: 140px;
  border-radius: 4px;
}

.remove-img {
  position: absolute;
  top: 4px;
  right: 4px;
  border: none;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.7);
  color: #ffffff;
  cursor: pointer;
  padding: 2px;
}

.graded-panel {
  margin-top: 10px;
  padding: 12px;
  border-radius: var(--radius-sm);
  background: var(--bg-subtle);
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 13px;
}

.ans-std {
  color: var(--success-text);
}

.tutor-cta {
  margin-top: 4px;
}

.submit-bar {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.preclass-box label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  font-weight: 500;
}

.err-inline {
  color: var(--danger-text);
  font-size: 13px;
}
</style>
