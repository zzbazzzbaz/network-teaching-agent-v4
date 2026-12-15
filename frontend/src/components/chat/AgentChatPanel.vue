<script setup lang="ts">
import { Chat } from '@ai-sdk/vue'
import { DefaultChatTransport, type UIMessage } from 'ai'
import { Send, Square, X } from 'lucide-vue-next'
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import { API_BASE_URL, getAuthToken } from '@/api/http'
import OssUploader, { type UploadedItem } from '@/components/common/OssUploader.vue'
import InlineQuizCard from './InlineQuizCard.vue'
import MarkdownRenderer from './MarkdownRenderer.vue'
import ToolCallCard from './ToolCallCard.vue'

const props = withDefaults(
  defineProps<{
    conversationId: string
    initialMessages: UIMessage[]
    mode?: 'teacher' | 'student'
    placeholder?: string
    quickPrompts?: string[]
    selectionContext?: string | null
  }>(),
  {
    mode: 'student',
    placeholder: '输入指令或问题...',
    quickPrompts: () => [],
    selectionContext: null,
  },
)

const emit = defineEmits<{
  turnFinished: []
  mistakeResolved: []
  clearSelection: []
}>()

const transport = new DefaultChatTransport({
  api: `${API_BASE_URL}/api/chat`,
  headers: (): Record<string, string> => {
    const token = getAuthToken()
    return token ? { Authorization: `Bearer ${token}` } : {}
  },
})

function buildChat() {
  return new Chat<UIMessage>({
    id: props.conversationId,
    messages: props.initialMessages,
    transport,
    onFinish: ({ message }) => {
      emit('turnFinished')
      const parts = message.parts || []
      const hasResolved = parts.some((p: any) => {
        const name =
          p.type === 'dynamic-tool'
            ? p.toolName
            : typeof p.type === 'string' && p.type.startsWith('tool-')
              ? p.type.slice(5)
              : ''
        return name === 'mark_mistake_resolved' && p.state === 'output-available'
      })
      if (hasResolved) {
        emit('mistakeResolved')
      }
    },
  })
}

const chat = shallowRef(buildChat())
const inputText = ref('')
const attachments = ref<UploadedItem[]>([])
const uploadError = ref('')
const listRef = ref<HTMLElement | null>(null)

watch(
  () => props.conversationId,
  () => {
    chat.value = buildChat()
    attachments.value = []
    uploadError.value = ''
  },
)

const isStreaming = computed(
  () => chat.value.status === 'submitted' || chat.value.status === 'streaming',
)

watch(
  () => chat.value.messages.length,
  async () => {
    await nextTick()
    if (listRef.value) {
      listRef.value.scrollTop = listRef.value.scrollHeight
    }
  },
)

function parseToolPart(part: any) {
  if (part.type === 'dynamic-tool') {
    return {
      isTool: true,
      toolName: String(part.toolName || ''),
      state: String(part.state || 'input-available'),
      input: part.input,
      output: part.output,
      errorText: part.errorText ? String(part.errorText) : undefined,
    }
  }
  if (typeof part.type === 'string' && part.type.startsWith('tool-')) {
    return {
      isTool: true,
      toolName: part.type.slice(5),
      state: String(part.state || 'input-available'),
      input: part.input,
      output: part.output,
      errorText: part.errorText ? String(part.errorText) : undefined,
    }
  }
  return null
}

function isQuizOutput(toolName: string, output: any): boolean {
  return toolName === 'quiz_student' && output && typeof output === 'object' && output.attempt_id
}

function onUploaded(item: UploadedItem) {
  uploadError.value = ''
  attachments.value.push(item)
}

function removeAttachment(idx: number) {
  attachments.value.splice(idx, 1)
}

async function sendText(rawText?: string) {
  const text = (rawText ?? inputText.value).trim()
  if ((!text && attachments.value.length === 0) || isStreaming.value) return

  const promptToSend =
    text || `请解析我上传的文件：${attachments.value.map((a) => a.filename).join('、')}`
  const attachedIds = attachments.value.map((a) => a.fileId)
  const sel = props.selectionContext || undefined

  if (!rawText) inputText.value = ''
  attachments.value = []
  emit('clearSelection')

  await chat.value.sendMessage(
    { text: promptToSend },
    {
      body: {
        attached_file_ids: attachedIds.length ? attachedIds : undefined,
        selection_context: sel,
      },
    },
  )
}

function handleKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    void sendText()
  }
}

defineExpose({
  sendExternalPrompt: (prompt: string) => sendText(prompt),
})
</script>

<template>
  <div class="chat-shell">
    <div ref="listRef" class="chat-messages">
      <div v-if="chat.messages.length === 0" class="chat-empty">
        <div class="empty-title">
          {{ mode === 'teacher' ? '教研助教就绪' : '苏格拉底伴学导师就绪' }}
        </div>
        <div class="empty-sub">
          {{
            mode === 'teacher'
              ? '可直接上传课表(.xlsx)与授课计划(.docx)，或用自然语言生成预习/复习任务与学情简报。'
              : '我会通过分步提问引导你自主思考，不会直接替代你给出标准答案。'
          }}
        </div>
        <div v-if="quickPrompts.length" class="quick-prompts">
          <button
            v-for="qp in quickPrompts"
            :key="qp"
            type="button"
            class="quick-chip"
            @click="sendText(qp)"
          >
            {{ qp }}
          </button>
        </div>
      </div>

      <div
        v-for="msg in chat.messages"
        :key="msg.id"
        class="msg-row"
        :class="msg.role === 'user' ? 'msg-user' : 'msg-assistant'"
      >
        <div class="msg-bubble">
          <template v-for="(part, idx) in msg.parts" :key="idx">
            <div v-if="part.type === 'text' && part.text" class="part-text">
              <MarkdownRenderer v-if="msg.role === 'assistant'" :content="part.text" />
              <div v-else class="user-text">{{ part.text }}</div>
            </div>
            <template v-else-if="parseToolPart(part)">
              <InlineQuizCard
                v-if="
                  parseToolPart(part)?.state === 'output-available' &&
                  isQuizOutput(parseToolPart(part)!.toolName, parseToolPart(part)!.output)
                "
                :quiz="parseToolPart(part)!.output"
              />
              <ToolCallCard
                v-else
                :tool-name="parseToolPart(part)!.toolName"
                :state="parseToolPart(part)!.state"
                :input="parseToolPart(part)!.input"
                :output="parseToolPart(part)!.output"
                :error-text="parseToolPart(part)!.errorText"
              />
            </template>
          </template>
        </div>
      </div>

      <div v-if="chat.error" class="chat-error">对话异常：{{ chat.error.message }}</div>
    </div>

    <div class="chat-composer">
      <div v-if="selectionContext" class="selection-pill">
        <span class="selection-label">已摘录教材片段：{{ selectionContext.slice(0, 60) }}...</span>
        <button type="button" class="pill-close" @click="emit('clearSelection')">
          <X :size="12" />
        </button>
      </div>

      <div v-if="attachments.length || uploadError" class="attachment-bar">
        <span v-for="(att, idx) in attachments" :key="att.fileId" class="att-chip">
          {{ att.filename }}
          <button type="button" class="pill-close" @click="removeAttachment(idx)">
            <X :size="12" />
          </button>
        </span>
        <span v-if="uploadError" class="upload-err">{{ uploadError }}</span>
      </div>

      <div class="composer-tools">
        <template v-if="mode === 'teacher'">
          <OssUploader
            purpose="timetable"
            accept=".xlsx"
            label="传课表(.xlsx)"
            :disabled="isStreaming"
            @uploaded="onUploaded"
            @error="(msg) => (uploadError = msg)"
          />
          <OssUploader
            purpose="syllabus"
            accept=".docx"
            label="传授课计划(.docx)"
            :disabled="isStreaming"
            @uploaded="onUploaded"
            @error="(msg) => (uploadError = msg)"
          />
        </template>
        <OssUploader
          v-else
          purpose="chat_image"
          accept=".jpg,.jpeg,.png,.webp"
          label="传题目截图"
          :disabled="isStreaming"
          @uploaded="onUploaded"
          @error="(msg) => (uploadError = msg)"
        />
      </div>

      <div class="composer-input-row">
        <textarea
          v-model="inputText"
          class="textarea composer-textarea"
          rows="2"
          :placeholder="placeholder"
          @keydown="handleKeydown"
        />
        <button
          v-if="isStreaming"
          type="button"
          class="btn btn-danger send-btn"
          @click="chat.stop()"
        >
          <Square :size="15" />
          停止
        </button>
        <button
          v-else
          type="button"
          class="btn btn-primary send-btn"
          :disabled="!inputText.trim() && attachments.length === 0"
          @click="sendText()"
        >
          <Send :size="15" />
          发送
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.chat-shell {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  background: var(--bg-surface);
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.chat-empty {
  margin: auto;
  text-align: center;
  max-width: 420px;
  padding: 20px;
}

.empty-title {
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 6px;
}

.empty-sub {
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.6;
}

.quick-prompts {
  margin-top: 14px;
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.quick-chip {
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid var(--brand-border);
  background: var(--brand-soft);
  color: var(--brand-primary);
  font-size: 12px;
  cursor: pointer;
}

.msg-row {
  display: flex;
}

.msg-user {
  justify-content: flex-end;
}

.msg-assistant {
  justify-content: flex-start;
}

.msg-bubble {
  max-width: 88%;
  padding: 10px 14px;
  border-radius: var(--radius-md);
}

.msg-user .msg-bubble {
  background: var(--brand-primary);
  color: #ffffff;
}

.msg-assistant .msg-bubble {
  background: var(--bg-subtle);
  border: 1px solid var(--border-subtle);
  width: 100%;
}

.user-text {
  white-space: pre-wrap;
  line-height: 1.5;
}

.chat-error {
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--danger-bg);
  color: var(--danger-text);
  font-size: 13px;
}

.chat-composer {
  border-top: 1px solid var(--border-subtle);
  padding: 10px 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.selection-pill,
.attachment-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.selection-label,
.att-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 8px;
  border-radius: var(--radius-sm);
  background: var(--brand-soft);
  color: var(--brand-primary);
  font-size: 12px;
}

.pill-close {
  border: none;
  background: transparent;
  cursor: pointer;
  color: inherit;
  padding: 0;
  display: inline-flex;
}

.upload-err {
  color: var(--danger-text);
  font-size: 12px;
}

.composer-tools {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.composer-input-row {
  display: flex;
  gap: 8px;
  align-items: flex-end;
}

.composer-textarea {
  resize: none;
}

.send-btn {
  height: 54px;
  white-space: nowrap;
}
</style>
