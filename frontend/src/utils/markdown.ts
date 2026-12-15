import katex from 'katex'
import MarkdownIt from 'markdown-it'
import type StateBlock from 'markdown-it/lib/rules_block/state_block.mjs'
import type StateInline from 'markdown-it/lib/rules_inline/state_inline.mjs'
import type Token from 'markdown-it/lib/token.mjs'
import { API_BASE_URL } from '@/api/http'

function mathInlinePlugin(md: MarkdownIt): void {
  function inlineRule(state: StateInline, silent: boolean): boolean {
    if (state.src[state.pos] !== '$') return false
    const isDisplay = state.src[state.pos + 1] === '$'
    const delim = isDisplay ? '$$' : '$'
    const start = state.pos + delim.length
    let pos = start
    while (pos < state.posMax) {
      if (state.src[pos] === '\\') {
        pos += 2
        continue
      }
      if (state.src.startsWith(delim, pos)) {
        const content = state.src.slice(start, pos).trim()
        if (!content) return false
        if (!silent) {
          const token = state.push(isDisplay ? 'math_inline_block' : 'math_inline', 'math', 0)
          token.content = content
        }
        state.pos = pos + delim.length
        return true
      }
      pos += 1
    }
    return false
  }

  function blockRule(
    state: StateBlock,
    startLine: number,
    endLine: number,
    silent: boolean,
  ): boolean {
    const startPos = state.bMarks[startLine] + state.tShift[startLine]
    const maxPos = state.eMarks[startLine]
    if (!state.src.slice(startPos, maxPos).trimStart().startsWith('$$')) return false

    const firstLine = state.src.slice(startPos, maxPos).trim()
    if (firstLine.length > 2 && firstLine.endsWith('$$')) {
      if (silent) return true
      const token = state.push('math_block', 'math', 0)
      token.content = firstLine.slice(2, -2).trim()
      token.map = [startLine, startLine + 1]
      state.line = startLine + 1
      return true
    }

    let nextLine = startLine + 1
    let found = false
    while (nextLine < endLine) {
      const lStart = state.bMarks[nextLine] + state.tShift[nextLine]
      const lMax = state.eMarks[nextLine]
      if (state.src.slice(lStart, lMax).trim().endsWith('$$')) {
        found = true
        break
      }
      nextLine += 1
    }
    if (!found) return false
    if (silent) return true

    const lines: string[] = []
    for (let i = startLine; i <= nextLine; i += 1) {
      lines.push(state.src.slice(state.bMarks[i], state.eMarks[i]))
    }
    const raw = lines.join('\n').trim()
    const content = raw.slice(2, -2).trim()
    const token = state.push('math_block', 'math', 0)
    token.content = content
    token.map = [startLine, nextLine + 1]
    state.line = nextLine + 1
    return true
  }

  md.inline.ruler.after('escape', 'math_inline', inlineRule)
  md.block.ruler.after('blockquote', 'math_block', blockRule, {
    alt: ['paragraph', 'reference', 'blockquote', 'list'],
  })

  md.renderer.rules.math_inline = (tokens: Token[], idx: number) =>
    katex.renderToString(tokens[idx].content, { throwOnError: false, displayMode: false })

  md.renderer.rules.math_inline_block = (tokens: Token[], idx: number) =>
    katex.renderToString(tokens[idx].content, { throwOnError: false, displayMode: true })

  md.renderer.rules.math_block = (tokens: Token[], idx: number) =>
    `<div class="katex-block">${katex.renderToString(tokens[idx].content, {
      throwOnError: false,
      displayMode: true,
    })}</div>`
}

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true,
})

md.use(mathInlinePlugin)

const defaultFence = md.renderer.rules.fence
md.renderer.rules.fence = (tokens, idx, options, env, self) => {
  const token = tokens[idx]
  if (token.info.trim().toLowerCase() === 'mermaid') {
    const encoded = encodeURIComponent(token.content.trim())
    return `<div class="mermaid-wrapper" data-mermaid="${encoded}"></div>`
  }
  return defaultFence
    ? defaultFence(tokens, idx, options, env, self)
    : `<pre><code>${md.utils.escapeHtml(token.content)}</code></pre>`
}

const defaultImage = md.renderer.rules.image
md.renderer.rules.image = (tokens, idx, options, env, self) => {
  const token = tokens[idx]
  const srcIdx = token.attrIndex('src')
  if (srcIdx >= 0 && token.attrs) {
    const rawSrc = token.attrs[srcIdx][1]
    if (rawSrc.startsWith('/api/') && API_BASE_URL) {
      token.attrs[srcIdx][1] = `${API_BASE_URL}${rawSrc}`
    }
  }
  return defaultImage
    ? defaultImage(tokens, idx, options, env, self)
    : self.renderToken(tokens, idx, options)
}

export function renderMarkdownHtml(source: string): string {
  if (!source) return ''
  return md.render(source)
}
