<script setup lang="ts">
import { Plus, Save, Send, Sparkles, Trash2 } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import {
  fetchTeacherLessonTasks,
  publishTeacherTask,
  saveTeacherTask,
  type TaskQuestionUpsertPayload,
} from '@/api/tasks'
import MarkdownRenderer from '@/components/chat/MarkdownRenderer.vue'
import type { LessonScheduleRead, TeacherTaskDetail } from '@/types/api'

const props = defineProps<{
  lessons: LessonScheduleRead[]
  selectedLessonNo: number
}>()

const emit = defineEmits<{
  'update:selectedLessonNo': [lessonNo: number]
  refreshSchedule: []
  askAgent: [prompt: string]
}>()

const kind = ref<'preview' | 'review'>('preview')
const loading = ref(false)
const saving = ref(false)
const message = ref('')
const errorMsg = ref('')

const taskDetail = ref<TeacherTaskDetail | null>(null)
const guideDraft = ref('')
const questionsDraft = ref<TaskQuestionUpsertPayload[]>([])

const currentLesson = computed(() =>
  props.lessons.find((l) => l.lesson_no === props.selectedLessonNo),
)

async function loadTask() {
  if (!props.selectedLessonNo) return
  loading.value = true
  errorMsg.value = ''
  message.value = ''
  try {
    const bundle = await fetchTeacherLessonTasks(props.selectedLessonNo)
    const active = kind.value === 'preview' ? bundle.preview : bundle.review
    taskDetail.value = active
    guideDraft.value = active?.guide_markdown || ''
    questionsDraft.value = (active?.questions || []).map((q) => ({
      id: q.id,
      order_no: q.order_no,
      question_type: q.question_type,
      chapter_code: q.chapter_code,
      knowledge_tag: q.knowledge_tag,
      stem: q.stem,
      options: q.options ? [...q.options] : null,
      correct_answer: q.correct_answer,
      explanation: q.explanation,
      rubric: q.rubric ? q.rubric.map((r) => ({ ...r })) : null,
      source_ref: q.source_ref,
    }))
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '加载任务失败'
    taskDetail.value = null
    guideDraft.value = ''
    questionsDraft.value = []
  } finally {
    loading.value = false
  }
}

watch([() => props.selectedLessonNo, kind], () => {
  void loadTask()
})

defineExpose({ reload: loadTask })

function addEmptyQuestion() {
  const nextOrder = questionsDraft.value.length + 1
  questionsDraft.value.push({
    order_no: nextOrder,
    question_type: kind.value === 'preview' ? 'single_choice' : 'short_answer',
    chapter_code: '01-概述',
    knowledge_tag: currentLesson.value?.chapters_summary.slice(0, 30) || '核心概念',
    stem: '',
    options: kind.value === 'preview' ? ['A. ', 'B. ', 'C. ', 'D. '] : null,
    correct_answer: kind.value === 'preview' ? 'A' : '',
    explanation: '',
    rubric:
      kind.value === 'preview' ? null : [{ criterion: '关键概念与核心步骤表述准确', weight: 1.0 }],
    source_ref: null,
  })
}

function removeQuestion(idx: number) {
  questionsDraft.value.splice(idx, 1)
  questionsDraft.value.forEach((q, i) => {
    q.order_no = i + 1
  })
}

function onTypeChange(q: TaskQuestionUpsertPayload) {
  if (q.question_type === 'single_choice' && !q.options) {
    q.options = ['A. ', 'B. ', 'C. ', 'D. ']
    q.rubric = null
  } else if (q.question_type === 'true_false') {
    q.options = ['正确', '错误']
    q.correct_answer = '正确'
    q.rubric = null
  } else if (q.question_type === 'short_answer') {
    q.options = null
    if (!q.rubric || q.rubric.length === 0) {
      q.rubric = [{ criterion: '公式与核心推导正确', weight: 1.0 }]
    }
  }
}

async function handleSave() {
  saving.value = true
  errorMsg.value = ''
  message.value = ''
  try {
    questionsDraft.value.forEach((q, i) => {
      q.order_no = i + 1
    })
    const saved = await saveTeacherTask(props.selectedLessonNo, kind.value, {
      guide_markdown: guideDraft.value || null,
      questions: questionsDraft.value,
    })
    taskDetail.value = saved
    message.value = '已保存草稿'
    emit('refreshSchedule')
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '保存失败'
  } finally {
    saving.value = false
  }
}

async function handlePublish(published: boolean) {
  saving.value = true
  errorMsg.value = ''
  message.value = ''
  try {
    const updated = await publishTeacherTask(props.selectedLessonNo, kind.value, published)
    taskDetail.value = updated
    message.value = published ? '已发布给全班学生' : '已撤回为草稿'
    emit('refreshSchedule')
  } catch (e) {
    errorMsg.value = e instanceof Error ? e.message : '操作失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="editor-wrap">
    <div class="toolbar card">
      <div class="toolbar-left">
        <select
          class="select lesson-select"
          :value="selectedLessonNo"
          @change="
            emit('update:selectedLessonNo', Number(($event.target as HTMLSelectElement).value))
          "
        >
          <option v-for="l in lessons" :key="l.id" :value="l.lesson_no">
            第 {{ l.lesson_no }} 讲（第 {{ l.week_no }} 周 · {{ l.lesson_date }}）
          </option>
        </select>

        <div class="kind-tabs">
          <button
            type="button"
            class="btn btn-sm"
            :class="{ 'btn-primary': kind === 'preview' }"
            @click="kind = 'preview'"
          >
            课前预习
          </button>
          <button
            type="button"
            class="btn btn-sm"
            :class="{ 'btn-primary': kind === 'review' }"
            @click="kind = 'review'"
          >
            课后复习
          </button>
        </div>

        <span
          class="badge"
          :class="taskDetail?.status === 'published' ? 'badge-success' : 'badge-warning'"
        >
          {{ taskDetail ? (taskDetail.status === 'published' ? '已发布' : '草稿') : '未生成' }}
        </span>
      </div>

      <div class="toolbar-actions">
        <button
          type="button"
          class="btn btn-sm"
          @click="
            emit(
              'askAgent',
              `请帮我生成第 ${selectedLessonNo} 讲的${
                kind === 'preview' ? '课前预习' : '课后复习'
              }任务草稿`,
            )
          "
        >
          <Sparkles :size="14" />
          让助教生成草稿
        </button>
        <button type="button" class="btn btn-sm" :disabled="saving" @click="handleSave">
          <Save :size="14" />
          保存
        </button>
        <button
          v-if="taskDetail?.status !== 'published'"
          type="button"
          class="btn btn-primary btn-sm"
          :disabled="saving || !taskDetail"
          @click="handlePublish(true)"
        >
          <Send :size="14" />
          发布任务
        </button>
        <button
          v-else
          type="button"
          class="btn btn-sm"
          :disabled="saving"
          @click="handlePublish(false)"
        >
          撤回草稿
        </button>
      </div>
    </div>

    <div v-if="message" class="notice-ok">{{ message }}</div>
    <div v-if="errorMsg" class="notice-err">{{ errorMsg }}</div>

    <div v-if="loading" class="loading-box card">加载中...</div>

    <template v-else>
      <div v-if="kind === 'preview'" class="card guide-box">
        <div class="section-header">
          <h4>本节预习导读（支持 Markdown / KaTeX / Mermaid）</h4>
        </div>
        <div class="guide-split">
          <textarea
            v-model="guideDraft"
            class="textarea"
            rows="6"
            placeholder="输入 200~400 字核心概念脉络或 Mermaid 图表..."
          />
          <div class="guide-preview">
            <MarkdownRenderer :content="guideDraft || '导读预览区'" />
          </div>
        </div>
      </div>

      <div class="questions-section">
        <div class="section-header">
          <h4>题目列表（{{ questionsDraft.length }} 题）</h4>
          <button type="button" class="btn btn-sm" @click="addEmptyQuestion">
            <Plus :size="14" />
            新增题目
          </button>
        </div>

        <div v-for="(q, idx) in questionsDraft" :key="idx" class="q-card card">
          <div class="q-top">
            <span class="badge badge-brand">第 {{ idx + 1 }} 题</span>
            <select v-model="q.question_type" class="select type-select" @change="onTypeChange(q)">
              <option value="single_choice">单选题</option>
              <option value="true_false">判断题</option>
              <option value="short_answer">简答/计算题</option>
            </select>
            <input
              v-model="q.chapter_code"
              class="input chap-input"
              placeholder="章节如 03-数据链路层"
            />
            <input v-model="q.knowledge_tag" class="input tag-input" placeholder="考点标签" />
            <button type="button" class="btn btn-sm" @click="removeQuestion(idx)">
              <Trash2 :size="14" />
            </button>
          </div>

          <textarea
            v-model="q.stem"
            class="textarea"
            rows="3"
            placeholder="题干内容（支持 KaTeX 公式）"
          />

          <div v-if="q.options" class="options-editor">
            <div v-for="(_, oIdx) in q.options" :key="oIdx" class="opt-row">
              <input v-model="q.options[oIdx]" class="input" />
            </div>
          </div>

          <div class="q-meta-grid">
            <label>
              <span>参考答案</span>
              <input v-model="q.correct_answer" class="input" />
            </label>
            <label>
              <span>来源标注（可选，如 408 真题改编）</span>
              <input v-model="q.source_ref" class="input" />
            </label>
            <label class="full-col">
              <span>答案解析</span>
              <textarea v-model="q.explanation" class="textarea" rows="2" />
            </label>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.editor-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.toolbar {
  padding: 12px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.toolbar-left,
.toolbar-actions,
.kind-tabs {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.lesson-select {
  width: 260px;
}

.notice-ok {
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--success-bg);
  color: var(--success-text);
  font-size: 13px;
}

.notice-err {
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--danger-bg);
  color: var(--danger-text);
  font-size: 13px;
}

.loading-box {
  padding: 24px;
  text-align: center;
  color: var(--text-muted);
}

.guide-box {
  padding: 14px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.section-header h4 {
  margin: 0;
}

.guide-split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.guide-preview {
  padding: 10px 12px;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-sm);
  background: var(--bg-subtle);
  max-height: 240px;
  overflow: auto;
}

.questions-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.q-card {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.q-top {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.type-select {
  width: 130px;
}

.chap-input {
  width: 160px;
}

.tag-input {
  flex: 1;
  min-width: 140px;
}

.options-editor {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.q-meta-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.q-meta-grid label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  color: var(--text-secondary);
}

.full-col {
  grid-column: 1 / -1;
}
</style>
