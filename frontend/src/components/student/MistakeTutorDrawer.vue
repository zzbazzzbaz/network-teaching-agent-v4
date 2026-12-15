<script setup lang="ts">
import { CheckCircle2, X } from 'lucide-vue-next'
import { ref, watch } from 'vue'
import { openMistakeTutorSession } from '@/api/mistakes'
import AgentChatPanel from '@/components/chat/AgentChatPanel.vue'
import type { ConversationDetailRead } from '@/types/api'

const props = defineProps<{
  attemptId: string | null
  questionTitle: string
}>()

const emit = defineEmits<{
  close: []
  resolved: []
}>()

const loading = ref(false)
const errorMsg = ref('')
const session = ref<ConversationDetailRead | null>(null)
const justResolved = ref(false)

watch(
  () => props.attemptId,
  async (id) => {
    if (!id) {
      session.value = null
      return
    }
    loading.value = true
    errorMsg.value = ''
    justResolved.value = false
    try {
      session.value = await openMistakeTutorSession(id)
    } catch (e) {
      errorMsg.value = e instanceof Error ? e.message : '开启订正对话失败'
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

function onMistakeResolved() {
  justResolved.value = true
  emit('resolved')
}
</script>

<template>
  <div v-if="attemptId" class="drawer-mask" @click.self="emit('close')">
    <aside class="drawer-panel">
      <div class="drawer-head">
        <div>
          <div class="drawer-title">AI 导师苏格拉底错题订正</div>
          <div class="drawer-sub">{{ questionTitle }}</div>
        </div>
        <button type="button" class="btn btn-sm" @click="emit('close')">
          <X :size="15" />
        </button>
      </div>

      <div v-if="justResolved" class="resolved-banner">
        <CheckCircle2 :size="16" />
        <span>本题已完成苏格拉底订正并解锁通关状态！</span>
      </div>

      <div v-if="loading" class="drawer-loading">正在连接伴学导师...</div>
      <div v-else-if="errorMsg" class="drawer-err">{{ errorMsg }}</div>
      <div v-else-if="session" class="drawer-chat">
        <AgentChatPanel
          :key="session.id"
          :conversation-id="session.id"
          :initial-messages="session.ui_messages"
          mode="student"
          placeholder="描述你的思考步骤或回答导师的提问..."
          :quick-prompts="[
            '帮我诊断一下我这道题的错误原因，从第一步开始引导我',
            '我重新梳理一下思路，请你检验是否正确',
          ]"
          @mistake-resolved="onMistakeResolved"
        />
      </div>
    </aside>
  </div>
</template>

<style scoped>
.drawer-mask {
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.4);
  display: flex;
  justify-content: flex-end;
  z-index: 50;
}

.drawer-panel {
  width: min(560px, 100vw);
  height: 100%;
  background: var(--bg-surface);
  border-left: 1px solid var(--border-subtle);
  display: flex;
  flex-direction: column;
}

.drawer-head {
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.drawer-title {
  font-weight: 700;
  font-size: 15px;
}

.drawer-sub {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 2px;
}

.resolved-banner {
  padding: 10px 14px;
  background: var(--success-bg);
  color: var(--success-text);
  border-bottom: 1px solid var(--success-border);
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
}

.drawer-loading,
.drawer-err {
  padding: 24px;
  text-align: center;
}

.drawer-err {
  color: var(--danger-text);
}

.drawer-chat {
  flex: 1;
  min-height: 0;
}
</style>
