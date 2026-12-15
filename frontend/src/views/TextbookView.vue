<script setup lang="ts">
import { Search, Sparkles, X } from 'lucide-vue-next'
import { onMounted, ref } from 'vue'
import { createConversation } from '@/api/conversations'
import { fetchTextbookSection, fetchTextbookToc, searchTextbook } from '@/api/textbook'
import AgentChatPanel from '@/components/chat/AgentChatPanel.vue'
import MarkdownRenderer from '@/components/chat/MarkdownRenderer.vue'
import type {
  ConversationDetailRead,
  TextbookChapter,
  TextbookSearchHit,
  TextbookSectionDetail,
} from '@/types/api'

const toc = ref<TextbookChapter[]>([])
const activeSection = ref<TextbookSectionDetail | null>(null)
const searchQuery = ref('')
const searchHits = ref<TextbookSearchHit[]>([])
const selectedSnippet = ref('')
const showPopupBtn = ref(false)
const tutorSession = ref<ConversationDetailRead | null>(null)
const askDrawerOpen = ref(false)
const tutorChatRef = ref<InstanceType<typeof AgentChatPanel> | null>(null)

async function openSection(sectionId: string) {
  activeSection.value = await fetchTextbookSection(sectionId)
  searchHits.value = []
}

async function runSearch() {
  if (!searchQuery.value.trim()) {
    searchHits.value = []
    return
  }
  searchHits.value = await searchTextbook(searchQuery.value.trim())
}

function onArticleMouseUp() {
  const txt = window.getSelection()?.toString().trim() || ''
  if (txt.length >= 4) {
    selectedSnippet.value = txt.slice(0, 600)
    showPopupBtn.value = true
  } else {
    showPopupBtn.value = false
  }
}

async function openAskDrawer() {
  askDrawerOpen.value = true
  if (!tutorSession.value) {
    tutorSession.value = await createConversation({
      agent_kind: 'student_tutor',
      scene: 'textbook_ask',
      title: `教材精读：${activeSection.value?.section_code || '追问'}`,
    })
  }
}

onMounted(async () => {
  toc.value = await fetchTextbookToc()
  if (toc.value.length > 0 && toc.value[0].sections.length > 0) {
    await openSection(toc.value[0].sections[0].section_id)
  }
})
</script>

<template>
  <div class="textbook-layout">
    <aside class="toc-sidebar card">
      <form class="search-box" @submit.prevent="runSearch">
        <input v-model="searchQuery" type="text" class="input" placeholder="检索教材关键词..." />
        <button type="submit" class="btn btn-sm">
          <Search :size="14" />
        </button>
      </form>

      <div v-if="searchHits.length" class="search-hits">
        <div class="hits-head">
          <span>搜索结果 ({{ searchHits.length }})</span>
          <button type="button" class="clear-btn" @click="searchHits = []">清空</button>
        </div>
        <button
          v-for="hit in searchHits"
          :key="hit.section_id"
          type="button"
          class="hit-item"
          @click="openSection(hit.section_id)"
        >
          <strong>{{ hit.title }}</strong>
          <small>{{ hit.snippet }}</small>
        </button>
      </div>

      <div v-else class="toc-scroll">
        <div v-for="chap in toc" :key="chap.chapter" class="chap-block">
          <div class="chap-title">{{ chap.chapter }}</div>
          <button
            v-for="sec in chap.sections"
            :key="sec.section_id"
            type="button"
            class="sec-btn"
            :class="{ active: activeSection?.section_id === sec.section_id }"
            @click="openSection(sec.section_id)"
          >
            {{ sec.section_code }} {{ sec.title }}
          </button>
        </div>
      </div>
    </aside>

    <main class="reader-main card" @mouseup="onArticleMouseUp">
      <div class="reader-topbar">
        <div v-if="activeSection">
          <span class="badge badge-brand">{{ activeSection.chapter }}</span>
          <span v-if="activeSection.book_pages.length" class="pages-hint">
            教材第 {{ activeSection.book_pages.join('–') }} 页
          </span>
        </div>
        <div class="reader-actions">
          <button
            v-if="showPopupBtn"
            type="button"
            class="btn btn-primary btn-sm"
            @click="openAskDrawer"
          >
            <Sparkles :size="14" />
            向 AI 导师追问选中内容
          </button>
          <button type="button" class="btn btn-sm" @click="openAskDrawer">
            <Sparkles :size="14" />
            就本节提问
          </button>
        </div>
      </div>

      <div v-if="activeSection" class="reader-scroll">
        <MarkdownRenderer :content="activeSection.content_markdown" />
      </div>
    </main>

    <aside v-if="askDrawerOpen && tutorSession" class="ask-drawer card">
      <div class="drawer-head">
        <strong>教材划词伴学</strong>
        <button type="button" class="btn btn-sm" @click="askDrawerOpen = false">
          <X :size="14" />
        </button>
      </div>
      <div class="drawer-body">
        <AgentChatPanel
          ref="tutorChatRef"
          :key="tutorSession.id"
          :conversation-id="tutorSession.id"
          :initial-messages="tutorSession.ui_messages"
          :selection-context="selectedSnippet || activeSection?.title"
          mode="student"
          placeholder="针对刚才阅读的教材内容提问..."
          @clear-selection="selectedSnippet = ''"
        />
      </div>
    </aside>
  </div>
</template>

<style scoped>
.textbook-layout {
  height: calc(100vh - 56px);
  padding: 14px;
  display: flex;
  gap: 14px;
}

.toc-sidebar {
  width: 280px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 12px;
  gap: 10px;
}

.search-box {
  display: flex;
  gap: 6px;
}

.toc-scroll,
.search-hits {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.hits-head {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-muted);
}

.clear-btn {
  border: none;
  background: transparent;
  color: var(--brand-primary);
  cursor: pointer;
}

.hit-item {
  text-align: left;
  padding: 8px;
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-sm);
  background: var(--bg-subtle);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.chap-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-primary);
  margin: 8px 0 4px;
}

.sec-btn {
  width: 100%;
  text-align: left;
  padding: 6px 8px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  cursor: pointer;
  font-size: 13px;
  color: var(--text-secondary);
}

.sec-btn:hover {
  background: var(--bg-subtle);
}

.sec-btn.active {
  background: var(--brand-soft);
  color: var(--brand-primary);
  font-weight: 600;
}

.reader-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.reader-topbar {
  padding: 10px 16px;
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.pages-hint {
  margin-left: 8px;
  font-size: 12px;
  color: var(--text-muted);
}

.reader-actions {
  display: flex;
  gap: 8px;
}

.reader-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 20px 26px;
}

.ask-drawer {
  width: 420px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.drawer-head {
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-subtle);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.drawer-body {
  flex: 1;
  min-height: 0;
}
</style>
