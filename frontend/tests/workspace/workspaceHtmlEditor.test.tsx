// @vitest-environment jsdom

import { createElement } from 'react'
import { act } from 'react'
import { createRoot } from 'react-dom/client'
import { describe, expect, it } from 'vitest'
import '@/core/workspace/workspaceEditorExtensions'
import { HtmlEditor } from '@/core/fields/richText/HtmlEditor'
import { createWikilinkExtensions } from '@/core/fields/richText/WikilinkExtension'
import { workspaceEditorExtensions } from '@/core/workspace/workspaceEditorExtensions'

async function renderHtmlEditor(value: string) {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  const extensions = [
    ...workspaceEditorExtensions,
    ...createWikilinkExtensions({
      pages: [{ id: 1, name: 'Untitled' }],
    }),
  ]

  await act(async () => {
    root.render(
      createElement(HtmlEditor, {
        value,
        onChange: () => {},
        extensions,
        className: 'field-html-editor--canvas',
      }),
    )
  })

  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 50))
  })

  return { container, cleanup: () => {
    root.unmount()
    container.remove()
  } }
}

describe('workspace HtmlEditor', () => {
  it('renders editor content for converted html documents', async () => {
    const { container, cleanup } = await renderHtmlEditor('<p>[[Untitled]]</p>')

    expect(container.querySelector('.field-html-editor')).not.toBeNull()
    expect(container.querySelector('.field-html-editor__content')).not.toBeNull()
    expect(container.querySelector('.ProseMirror')?.textContent).toContain('Untitled')

    cleanup()
  })

  it('renders headings from markdown conversion', async () => {
    const { container, cleanup } = await renderHtmlEditor('<h1>Title</h1><p>Hello</p>')

    expect(container.querySelector('.ProseMirror h1')?.textContent).toBe('Title')
    expect(container.querySelector('.ProseMirror p')?.textContent).toBe('Hello')

    cleanup()
  })
})
