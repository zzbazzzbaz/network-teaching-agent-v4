<script setup lang="ts">
import mermaid from 'mermaid'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { renderMarkdownHtml } from '@/utils/markdown'

mermaid.initialize({
  startOnLoad: false,
  theme: 'neutral',
  securityLevel: 'strict',
})

const props = defineProps<{
  content: string
}>()

const containerRef = ref<HTMLElement | null>(null)
const renderedHtml = computed(() => renderMarkdownHtml(props.content))

let mermaidSeq = 0

async function renderMermaidDiagrams() {
  await nextTick()
  const root = containerRef.value
  if (!root) return
  const nodes = root.querySelectorAll<HTMLElement>('.mermaid-wrapper[data-mermaid]')
  for (const el of nodes) {
    const encoded = el.dataset.mermaid
    if (!encoded) continue
    const code = decodeURIComponent(encoded)
    mermaidSeq += 1
    try {
      const { svg } = await mermaid.render(`mmd-${mermaidSeq}`, code)
      el.innerHTML = svg
      el.removeAttribute('data-mermaid')
    } catch {
      el.textContent = code
    }
  }
}

onMounted(() => {
  void renderMermaidDiagrams()
})

watch(renderedHtml, () => {
  void renderMermaidDiagrams()
})
</script>

<template>
  <div ref="containerRef" class="markdown-body" v-html="renderedHtml" />
</template>
