import { mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { nextTick } from 'vue'
import { createI18n } from 'vue-i18n'
import { beforeAll, describe, expect, it, vi } from 'vitest'

import { BaseDialog, ErrorState, LoadingState, ToastItem } from '@/shared/components'
import { messages } from '@/shared/i18n'
import { renderSafeMarkdown } from '@/shared/markdown'

function plugins() {
  return [createPinia(), createI18n({ legacy: false, locale: 'en', messages })]
}

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function showModal() { this.setAttribute('open', '') }
  HTMLDialogElement.prototype.close = function close() { this.removeAttribute('open') }
})

describe('safe Markdown', () => {
  it('escapes raw HTML and removes dangerous links while preserving safe formatting', () => {
    const output = renderSafeMarkdown('# Hello\n\n<script>alert(1)</script>\n[bad](javascript:alert(1)) [external](//evil.test) [safe](https://example.com)')
    expect(output).toContain('<h1>Hello</h1>')
    expect(output).not.toContain('<script>')
    expect(output).not.toContain('href="javascript:')
    expect(output).not.toContain('href="//evil.test')
    expect(output).toContain('target="_blank"')
    expect(output).toContain('rel="noopener noreferrer"')
  })
})

describe('shared components', () => {
  it('exposes accessible loading and retry states', async () => {
    const loading = mount(LoadingState, { global: { plugins: plugins() } })
    expect(loading.attributes('role')).toBe('status')
    expect(loading.attributes('aria-busy')).toBe('true')

    const error = mount(ErrorState, { props: { retryable: true }, global: { plugins: plugins() } })
    await error.get('button').trigger('click')
    expect(error.emitted('retry')).toHaveLength(1)
  })

  it('closes toast items manually and labels error messages as alerts', async () => {
    const wrapper = mount(ToastItem, {
      props: { toast: { duration: 0, id: 'toast-1', message: 'Failed', tone: 'error' } },
      global: { plugins: plugins() },
    })
    expect(wrapper.attributes('role')).toBe('alert')
    await wrapper.get('button').trigger('click')
    expect(wrapper.emitted('close')).toEqual([['toast-1']])
  })

  it('uses native dialog semantics and emits controlled close events', async () => {
    const wrapper = mount(BaseDialog, {
      attachTo: document.body,
      props: { modelValue: true, title: 'Confirm action' },
      global: { plugins: plugins() },
    })
    await nextTick()
    expect(wrapper.get('dialog').attributes()).toHaveProperty('open')
    const buttons = wrapper.findAll('button')
    await buttons[buttons.length - 1].trigger('click')
    expect(wrapper.emitted('confirm')).toHaveLength(1)
    expect(wrapper.emitted('update:modelValue')).toEqual([[false]])
    wrapper.unmount()
  })
})
