<script setup lang="ts">
import { CheckCircle2, ChevronDown, ChevronRight, Loader2, XCircle } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { getToolLabel } from '@/utils/toolLabels'

const props = defineProps<{
  toolName: string
  state: string
  input?: unknown
  output?: unknown
  errorText?: string
}>()

const expanded = ref(false)
const label = computed(() => getToolLabel(props.toolName))
const isDone = computed(() => props.state === 'output-available')
const isError = computed(() => props.state === 'output-error')
const isRunning = computed(() => !isDone.value && !isError.value)
</script>

<template>
  <div class="tool-card">
    <button type="button" class="tool-header" @click="expanded = !expanded">
      <span class="tool-status-icon">
        <Loader2 v-if="isRunning" :size="14" class="spin" />
        <CheckCircle2 v-else-if="isDone" :size="14" class="ok-icon" />
        <XCircle v-else :size="14" class="err-icon" />
      </span>
      <span class="tool-title">{{ label }}</span>
      <span class="tool-state-text">
        {{ isRunning ? '执行中' : isDone ? '已完成' : '异常' }}
      </span>
      <ChevronDown v-if="expanded" :size="14" />
      <ChevronRight v-else :size="14" />
    </button>
    <div v-if="expanded" class="tool-body">
      <div v-if="input !== undefined" class="tool-section">
        <div class="tool-section-label">调用参数</div>
        <pre>{{ JSON.stringify(input, null, 2) }}</pre>
      </div>
      <div v-if="output !== undefined" class="tool-section">
        <div class="tool-section-label">返回摘要</div>
        <pre>{{ JSON.stringify(output, null, 2) }}</pre>
      </div>
      <div v-if="errorText" class="tool-error">{{ errorText }}</div>
    </div>
  </div>
</template>

<style scoped>
.tool-card {
  margin: 6px 0;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-sm);
  background: var(--bg-subtle);
  overflow: hidden;
}

.tool-header {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: none;
  background: transparent;
  cursor: pointer;
  color: var(--text-secondary);
  font-size: 13px;
  text-align: left;
}

.tool-title {
  font-weight: 600;
  flex: 1;
}

.tool-state-text {
  font-size: 12px;
  color: var(--text-muted);
}

.ok-icon {
  color: var(--success-text);
}

.err-icon {
  color: var(--danger-text);
}

.spin {
  color: var(--brand-primary);
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.tool-body {
  padding: 8px 10px;
  border-top: 1px solid var(--border-subtle);
  background: var(--bg-surface);
}

.tool-section-label {
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.tool-body pre {
  margin: 0 0 8px;
  padding: 8px;
  background: var(--bg-subtle);
  border-radius: 4px;
  font-size: 12px;
  max-height: 220px;
  overflow: auto;
}

.tool-error {
  color: var(--danger-text);
  font-size: 12px;
}
</style>
