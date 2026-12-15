import { describe, expect, it } from 'vitest'
import { renderMarkdownHtml } from '@/utils/markdown'
import { getToolLabel } from '@/utils/toolLabels'

describe('markdown and katex renderer', () => {
  it('renders inline math and mermaid blocks while escaping raw html', () => {
    const src = [
      '信道容量公式：$C = W \\log_2(1 + S/N)$',
      '',
      '```mermaid',
      'sequenceDiagram',
      '  Client->>Server: SYN',
      '```',
      '',
      '<script>alert(1)</script>',
    ].join('\n')

    const html = renderMarkdownHtml(src)
    expect(html).toContain('class="katex"')
    expect(html).toContain('class="mermaid-wrapper"')
    expect(html).not.toContain('<script>')
    expect(html).toContain('&lt;script&gt;')
  })

  it('maps tool names to friendly Chinese labels', () => {
    expect(getToolLabel('inspect_course_files')).toBe('解析课表与授课计划文件')
    expect(getToolLabel('mark_mistake_resolved')).toBe('解锁错题已订正通关状态')
  })
})
