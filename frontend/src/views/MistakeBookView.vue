<script setup lang="ts">
import { MessageSquare, Sparkles } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { fetchMistakes } from '@/api/mistakes'
import MarkdownRenderer from '@/components/chat/MarkdownRenderer.vue'
import MistakeTutorDrawer from '@/components/student/MistakeTutorDrawer.vue'
import type { MistakeItemRead } from '@/types/api'

const router = useRouter()
const mistakes = ref<MistakeItemRead[]>([])
const loading = ref(true)
const statusFilter = ref('')
const typeFilter = ref('')
const drawerAttemptId = ref<string | null>(null)
const drawerTitle = ref('')

async function load() {
  loading.value = true
  try {
    mistakes.value = await fetchMistakes({
      mistake_status: statusFilter.value || undefined,
      question_type: typeFilter.value || undefined,
    })
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})

function openDrawer(m: MistakeItemRead) {
  drawerAttemptId.value = m.attempt_id
  drawerTitle.value = `${m.chapter_code} · ${m.knowledge_tag}`
}

function goVariantPractice(m: MistakeItemRead) {
  void router.push({
    name: 'student-chat',
    query: {
      prompt: `请针对考点「${m.knowledge_tag}」出一道同类变式随堂检验题并引导我巩固`,
    },
  })
}
</script>

<template>
  <div class="mistakes-page">
    <div class="page-head">
      <div>
        <h2>结构化错题本</h2>
        <p>自动收录预习、复习及对话随堂测的所有错题与部分正确题，支持苏格拉底订正与同类变式巩固</p>
      </div>
      <div class="filters">
        <select v-model="statusFilter" class="select filter-sel" @change="load">
          <option value="">全部状态</option>
          <option value="pending_fix">待订正</option>
          <option value="resolved">已订正</option>
        </select>
        <select v-model="typeFilter" class="select filter-sel" @change="load">
          <option value="">全部题型</option>
          <option value="single_choice">单选题</option>
          <option value="true_false">判断题</option>
          <option value="short_answer">简答/计算题</option>
        </select>
      </div>
    </div>

    <div v-if="loading" class="card state-box">加载中...</div>
    <div v-else-if="mistakes.length === 0" class="card state-box">暂无符合筛选条件的错题记录</div>

    <div v-else class="mistakes-list">
      <div v-for="m in mistakes" :key="m.attempt_id" class="card m-card">
        <div class="m-top">
          <div class="m-badges">
            <span class="badge badge-brand">{{ m.chapter_code }}</span>
            <span class="badge badge-neutral">{{ m.knowledge_tag }}</span>
            <span
              class="badge"
              :class="m.mistake_status === 'resolved' ? 'badge-success' : 'badge-warning'"
            >
              {{ m.mistake_status === 'resolved' ? '已订正' : '待订正' }}
            </span>
          </div>
          <div class="m-actions">
            <button type="button" class="btn btn-primary btn-sm" @click="openDrawer(m)">
              <MessageSquare :size="14" />
              {{ m.mistake_status === 'resolved' ? '回看订正对话' : '找 AI 导师订正' }}
            </button>
            <button type="button" class="btn btn-sm" @click="goVariantPractice(m)">
              <Sparkles :size="14" />
              出同类变式题
            </button>
          </div>
        </div>

        <MarkdownRenderer :content="m.stem" />

        <div class="m-detail">
          <div><strong>我的作答：</strong>{{ m.answer_text || '（无文字）' }}</div>
          <div v-if="m.answer_image_urls.length" class="m-imgs">
            <img v-for="(u, idx) in m.answer_image_urls" :key="idx" :src="u" alt="手写作答" />
          </div>
          <div><strong>批改反馈：</strong>{{ m.ai_feedback }}</div>
        </div>
      </div>
    </div>

    <MistakeTutorDrawer
      :attempt-id="drawerAttemptId"
      :question-title="drawerTitle"
      @close="drawerAttemptId = null"
      @resolved="load"
    />
  </div>
</template>

<style scoped>
.mistakes-page {
  max-width: 960px;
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
}

.page-head p {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--text-muted);
}

.filters {
  display: flex;
  gap: 8px;
}

.filter-sel {
  width: 130px;
}

.state-box {
  padding: 28px;
  text-align: center;
  color: var(--text-muted);
}

.mistakes-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.m-card {
  padding: 16px;
}

.m-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.m-badges,
.m-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.m-detail {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  background: var(--bg-subtle);
  font-size: 13px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.m-imgs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.m-imgs img {
  max-height: 120px;
  border-radius: 4px;
}
</style>
