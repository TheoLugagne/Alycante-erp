import type { Editor } from '@tiptap/core'

export function normalizeEditorLinkUrl(url: string): string {
  const trimmed = url.trim()
  if (!trimmed) {
    return ''
  }
  if (/^(https?|mailto|tel):/i.test(trimmed)) {
    return trimmed
  }
  if (trimmed.includes('@') && !trimmed.includes(' ')) {
    return `mailto:${trimmed}`
  }
  return `https://${trimmed}`
}

export function applyLinkToSelection(editor: Editor): void {
  const { from, to, empty } = editor.state.selection
  const previousUrl = editor.getAttributes('link').href as string | undefined
  const url = window.prompt('Link URL', previousUrl ?? 'https://')

  if (url === null) {
    return
  }

  if (empty) {
    if (url.trim() === '') {
      return
    }
    const href = normalizeEditorLinkUrl(url)
    editor.chain().focus().insertContent(`<a href="${href}">${href}</a>`).run()
    return
  }

  editor.chain().focus().setTextSelection({ from, to }).run()

  if (url.trim() === '') {
    editor.chain().focus().extendMarkRange('link').unsetLink().run()
    return
  }

  editor
    .chain()
    .focus()
    .extendMarkRange('link')
    .setLink({ href: normalizeEditorLinkUrl(url) })
    .run()
}
