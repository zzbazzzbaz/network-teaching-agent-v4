<script setup lang="ts">
import { MessageSquare, Plus, Trash2 } from 'lucide-vue-next'
import { nextTick, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  createConversation,
  deleteConversation,
  fetchConversation,
  listConversations,
} from '@/api/conversations'
import AgentChatPanel from '@/components/chat/AgentChatPanel.vue'
import type { ConversationDetailRead, ConversationSummaryRead } from '@/types/api'

const route = useRoute()
const list = ref<ConversationSummaryRead[]>([])
const active = ref<ConversationDetailRead | null>(null)
const chatRef = ref<InstanceType<typeof AgentChatPanel> | null>(null)

async function refreshList() {
  list.value = await listConversations()
}

async function openConv(id: string) {
  active.value = await fetchConversation(id)
}

async function createNew() {
  active.value = await createConversation({
    agent_kind: 'student_tutor',
    scene: 'free_chat',
    title: '新对话',
  })
  await refreshList()
}

async function removeConv(id: string) {
  await deleteConversation(id)
  await refreshList()
  if (active.value?.id === id) {
    if (list.value.length > 0) {
      await openConv(list.value[0].id)
    } else {
      await createNew()
    }
  }
}

onMounted(async () => {
  await refreshList()
  const initialPrompt = typeof route.query.prompt === 'string' ? route.query.prompt : ''
  if (initialPrompt) {
    await createNew()
    await nextTick()
    void chatRef.value?.sendExternalPrompt(initialPrompt)
  } else if (list.value.length > 0) {
    await openConv(list.value[0].id)
  } else {
    await createNew()
  }
})
</script>

<template>
  <div class="free-chat-layout">
    <aside class="conv-sidebar card">
      <button type="button" class="btn btn-primary btn-sm new-btn" @click="createNew">
        <Plus :size="14" />
        新建答疑会话
      </button>

      <div class="conv-list">
        <div
          v-for="c in list"
          :key="c.id"
          class="conv-item"
          :class="{ active: active?.id === c.id }"
          @click="openConv(c.id)"
        >
          <MessageSquare :size="14" />
          <span class="conv-title">{{ c.title }}</span>
          <button type="button" class="del-btn" @click.stop="removeConv(c.id)">
            <Trash2 :size="13" />
          </button>
        </div>
      </div>
    </aside>

    <section class="chat-pane card">
      <AgentChatPanel
        v-if="active"
        ref="chatRef"
        :key="active.id"
        :conversation-id="active.id"
        :initial-messages="active.ui_messages"
        mode="student"
        placeholder="提问计网概念、上传题目截图，或让导师画协议时序图..."
        :quick-prompts="[
          '用 Mermaid 时序图对比 TCP 三次握手与四次挥手',
          '帮我梳理 CIDR 最长前缀匹配的计算套路',
          '给我出一道 CSMA/CD 最短帧长随堂检测题',
        ]"
        @turn-finished="refreshList"
      />
    </section>
  </div>
</template>

<style scoped>
.free-chat-layout {
  height: calc(100vh - 56px);
  padding: 14px;
  display: flex;
  gap: 14px;
}

.conv-sidebar {
  width: 260px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.new-btn {
  width: 100%;
}

.conv-list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.conv-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 13px;
}

.conv-item:hover {
  background: var(--bg-subtle);
}

.conv-item.active {
  background: var(--brand-soft);
  color: var(--brand-primary);
  font-weight: 600;
}

.conv-title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.del-btn {
  border: none;
  background: transparent;
  color: var(--text-muted);
  cursor: pointer;
  padding: 0;
}

.chat-pane {
  flex: 1;
  overflow: hidden;
}
</style>
