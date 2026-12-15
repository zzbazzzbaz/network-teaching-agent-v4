import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import AgentChatPanel from '@/components/chat/AgentChatPanel.vue'

describe('AgentChatPanel', () => {
  it('renders teacher upload controls and empty state without proxy errors', () => {
    const wrapper = mount(AgentChatPanel, {
      props: {
        conversationId: 'conv-test-1',
        initialMessages: [],
        mode: 'teacher',
        quickPrompts: ['帮我解析已上传的课表和授课计划'],
      },
    })

    expect(wrapper.text()).toContain('教研助教就绪')
    expect(wrapper.text()).toContain('传课表(.xlsx)')
    expect(wrapper.text()).toContain('传授课计划(.docx)')
    expect(wrapper.text()).toContain('帮我解析已上传的课表和授课计划')
  })
})
