<script setup lang="ts">
import { BarChart3, CalendarDays, ClipboardEdit, Plus, Users } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { createConversation, fetchConversation, listConversations } from '@/api/conversations'
import { fetchScheduleOverview } from '@/api/schedule'
import AgentChatPanel from '@/components/chat/AgentChatPanel.vue'
import AnalyticsPanel from '@/components/teacher/AnalyticsPanel.vue'
import SchedulePanel from '@/components/teacher/SchedulePanel.vue'
import StudentManagerPanel from '@/components/teacher/StudentManagerPanel.vue'
import TaskEditorPanel from '@/components/teacher/TaskEditorPanel.vue'
import type {
  ConversationDetailRead,
  ConversationSummaryRead,
  ScheduleOverviewResponse,
} from '@/types/api'

type TabKey = 'schedule' | 'tasks' | 'analytics' | 'students'

const activeTab = ref<TabKey>('schedule')
const overview = ref<ScheduleOverviewResponse | null>(null)
const selectedLessonNo = ref(1)

const conversations = ref<ConversationSummaryRead[]>([])
const activeConv = ref<ConversationDetailRead | null>(null)
const chatLoading = ref(false)
const chatError = ref('')

const chatRef = ref<InstanceType<typeof AgentChatPanel> | null>(null)
const taskPanelRef = ref<InstanceType<typeof TaskEditorPanel> | null>(null)
const analyticsPanelRef = ref<InstanceType<typeof AnalyticsPanel> | null>(null)
const studentPanelRef = ref<InstanceType<typeof StudentManagerPanel> | null>(null)

async function refreshSchedule() {
  try {
    const res = await fetchScheduleOverview()
    overview.value = res
    if (
      res.lessons.length > 0 &&
      !res.lessons.some((l) => l.lesson_no === selectedLessonNo.value)
    ) {
      selectedLessonNo.value = res.next_lesson_no || res.lessons[0].lesson_no
    }
  } catch {
    overview.value = null
  }
}

async function initTeacherChat() {
  chatLoading.value = true
  chatError.value = ''
  try {
    const list = await listConversations('workbench')
    conversations.value = list
    if (list.length > 0) {
      activeConv.value = await fetchConversation(list[0].id)
    } else {
      activeConv.value = await createConversation({
        agent_kind: 'teacher_copilot',
        scene: 'workbench',
        title: '教研助教对话',
      })
      conversations.value = await listConversations('workbench')
    }
  } catch (e) {
    chatError.value = e instanceof Error ? e.message : '加载助教对话失败'
  } finally {
    chatLoading.value = false
  }
}

async function startNewConversation() {
  chatError.value = ''
  try {
    activeConv.value = await createConversation({
      agent_kind: 'teacher_copilot',
      scene: 'workbench',
      title: '教研助教对话',
    })
    conversations.value = await listConversations('workbench')
  } catch (e) {
    chatError.value = e instanceof Error ? e.message : '新建会话失败'
  }
}

async function switchConversation(id: string) {
  activeConv.value = await fetchConversation(id)
}

function handleTurnFinished() {
  void refreshSchedule()
  taskPanelRef.value?.reload()
  analyticsPanelRef.value?.reload()
  studentPanelRef.value?.reload()
}

function askAgent(prompt: string) {
  void chatRef.value?.sendExternalPrompt(prompt)
}

function openTaskForLesson(lessonNo: number) {
  selectedLessonNo.value = lessonNo
  activeTab.value = 'tasks'
}

function openAnalyticsForLesson(lessonNo: number) {
  selectedLessonNo.value = lessonNo
  activeTab.value = 'analytics'
}

onMounted(async () => {
  await Promise.all([refreshSchedule(), initTeacherChat()])
})
</script>

<template>
  <div class="workbench-grid">
    <section class="left-copilot card">
      <div class="copilot-header">
        <select
          v-if="activeConv"
          class="select conv-select"
          :value="activeConv.id"
          @change="switchConversation(($event.target as HTMLSelectElement).value)"
        >
          <option v-for="c in conversations" :key="c.id" :value="c.id">{{ c.title }}</option>
        </select>
        <button type="button" class="btn btn-sm" @click="startNewConversation">
          <Plus :size="14" />
          新会话
        </button>
      </div>

      <div v-if="activeConv" class="copilot-body">
        <AgentChatPanel
          ref="chatRef"
          :key="activeConv.id"
          :conversation-id="activeConv.id"
          :initial-messages="activeConv.ui_messages"
          mode="teacher"
          placeholder="指挥教研助教：解析双表排课、按讲生成草稿、微调题目、分析学情..."
          :quick-prompts="[
            '帮我解析已上传的课表和授课计划',
            '生成第 1 讲的课前预习和课后复习草稿',
            '查看当前班级学情与待订正名单',
          ]"
          @turn-finished="handleTurnFinished"
        />
      </div>
      <div v-else class="copilot-fallback">
        <span v-if="chatLoading">正在加载教研助教...</span>
        <template v-else>
          <span class="err-msg">{{ chatError || '未加载到会话' }}</span>
          <button type="button" class="btn btn-sm btn-primary" @click="initTeacherChat">
            重试加载
          </button>
        </template>
      </div>
    </section>

    <section class="right-workspace">
      <div class="tabs-bar card">
        <button
          type="button"
          class="tab-btn"
          :class="{ active: activeTab === 'schedule' }"
          @click="activeTab = 'schedule'"
        >
          <CalendarDays :size="15" />
          16 讲教学日程
        </button>
        <button
          type="button"
          class="tab-btn"
          :class="{ active: activeTab === 'tasks' }"
          @click="activeTab = 'tasks'"
        >
          <ClipboardEdit :size="15" />
          预习 / 复习编辑器
        </button>
        <button
          type="button"
          class="tab-btn"
          :class="{ active: activeTab === 'analytics' }"
          @click="activeTab = 'analytics'"
        >
          <BarChart3 :size="15" />
          学情看板与简报
        </button>
        <button
          type="button"
          class="tab-btn"
          :class="{ active: activeTab === 'students' }"
          @click="activeTab = 'students'"
        >
          <Users :size="15" />
          学生账号管理
        </button>
      </div>

      <div class="tab-content">
        <SchedulePanel
          v-if="activeTab === 'schedule'"
          :overview="overview"
          @refresh="refreshSchedule"
          @open-task="openTaskForLesson"
          @open-analytics="openAnalyticsForLesson"
          @ask-agent="askAgent"
        />
        <TaskEditorPanel
          v-else-if="activeTab === 'tasks'"
          ref="taskPanelRef"
          v-model:selected-lesson-no="selectedLessonNo"
          :lessons="overview?.lessons || []"
          @refresh-schedule="refreshSchedule"
          @ask-agent="askAgent"
        />
        <AnalyticsPanel
          v-else-if="activeTab === 'analytics'"
          ref="analyticsPanelRef"
          v-model:selected-lesson-no="selectedLessonNo"
          :lessons="overview?.lessons || []"
          @ask-agent="askAgent"
        />
        <StudentManagerPanel v-else ref="studentPanelRef" />
      </div>
    </section>
  </div>
</template>

<style scoped>
.workbench-grid {
  height: calc(100vh - 56px);
  padding: 14px;
  display: grid;
  grid-template-columns: 440px 1fr;
  gap: 14px;
}

.left-copilot {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-height: 0;
}

.copilot-header {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  gap: 8px;
  align-items: center;
}

.conv-select {
  flex: 1;
}

.copilot-body {
  flex: 1;
  min-height: 0;
}

.copilot-fallback {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 20px;
  color: var(--text-muted);
  font-size: 13px;
}

.err-msg {
  color: var(--danger-text);
}

.right-workspace {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
  overflow: hidden;
}

.tabs-bar {
  padding: 6px;
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}

.tab-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  color: var(--text-secondary);
  cursor: pointer;
  font-weight: 500;
}

.tab-btn.active {
  background: var(--brand-soft);
  color: var(--brand-primary);
  font-weight: 600;
}

.tab-content {
  flex: 1;
  overflow-y: auto;
  padding-right: 2px;
}

@media (max-width: 1024px) {
  .workbench-grid {
    grid-template-columns: 1fr;
    height: auto;
  }
  .left-copilot {
    height: 560px;
  }
}
</style>
