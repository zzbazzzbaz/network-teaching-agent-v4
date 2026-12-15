<script setup lang="ts">
import { CheckCircle2, HelpCircle, XCircle } from 'lucide-vue-next'
import { ref } from 'vue'
import { submitChatQuizAnswer } from '@/api/mistakes'
import type { QuizAnswerResponse } from '@/types/api'
import MarkdownRenderer from './MarkdownRenderer.vue'

interface QuizPayload {
  attempt_id: string
  question_type: string
  chapter_code: string
  knowledge_tag: string
  stem: string
  options: string[]
}

const props = defineProps<{
  quiz: QuizPayload
}>()

const selected = ref('')
const submitting = ref(false)
const submitError = ref('')
const result = ref<QuizAnswerResponse | null>(null)

async function handleSubmit() {
  if (!selected.value || submitting.value || result.value) return
  submitting.value = true
  submitError.value = ''
  try {
    result.value = await submitChatQuizAnswer(props.quiz.attempt_id, selected.value)
  } catch (e) {
    submitError.value = e instanceof Error ? e.message : '提交失败'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="quiz-card">
    <div class="quiz-meta">
      <span class="badge badge-brand">
        <HelpCircle :size="12" />
        随堂小测 · {{ quiz.chapter_code }}
      </span>
      <span class="quiz-tag">{{ quiz.knowledge_tag }}</span>
    </div>

    <div class="quiz-stem">
      <MarkdownRenderer :content="quiz.stem" />
    </div>

    <div class="quiz-options">
      <label
        v-for="opt in quiz.options"
        :key="opt"
        class="quiz-option"
        :class="{ 'is-selected': selected === opt }"
      >
        <input
          v-model="selected"
          type="radio"
          :name="`quiz-${quiz.attempt_id}`"
          :value="opt"
          :disabled="Boolean(result)"
        />
        <span>{{ opt }}</span>
      </label>
    </div>

    <div v-if="!result" class="quiz-actions">
      <button
        type="button"
        class="btn btn-primary btn-sm"
        :disabled="!selected || submitting"
        @click="handleSubmit"
      >
        {{ submitting ? '判分中...' : '提交检验' }}
      </button>
      <span v-if="submitError" class="err-msg">{{ submitError }}</span>
    </div>

    <div v-else class="quiz-result" :class="result.is_correct ? 'result-ok' : 'result-bad'">
      <div class="result-title">
        <CheckCircle2 v-if="result.is_correct" :size="16" />
        <XCircle v-else :size="16" />
        <span>
          {{ result.is_correct ? '回答正确' : `回答有误（标准答案：${result.correct_answer}）` }}
        </span>
      </div>
      <MarkdownRenderer :content="result.explanation" />
    </div>
  </div>
</template>

<style scoped>
.quiz-card {
  margin: 10px 0;
  padding: 12px 14px;
  border: 1px solid var(--brand-border);
  border-radius: var(--radius-md);
  background: var(--brand-soft);
}

.quiz-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.quiz-tag {
  font-size: 12px;
  color: var(--text-secondary);
}

.quiz-stem {
  margin-bottom: 10px;
}

.quiz-options {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.quiz-option {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  cursor: pointer;
}

.quiz-option.is-selected {
  border-color: var(--brand-primary);
}

.quiz-actions {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
}

.err-msg {
  color: var(--danger-text);
  font-size: 12px;
}

.quiz-result {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
}

.result-ok {
  background: var(--success-bg);
  border: 1px solid var(--success-border);
}

.result-bad {
  background: var(--danger-bg);
  border: 1px solid var(--danger-border);
}

.result-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  margin-bottom: 4px;
}
</style>
