// @vitest-environment jsdom

import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { HtmlField } from '@/core/fields/Html'
import { sanitizeHtml } from '@/core/fields/richText/sanitizeHtml'
import { htmlPreview } from '@/core/fields/richText/plainTextPreview'

describe('HtmlField', () => {
  it('renders editor wrapper in edit mode', () => {
    const markup = renderToStaticMarkup(
      createElement(HtmlField, {
        field: {
          name: 'bio_html',
          type: 'html',
          string: 'Bio (HTML)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '<p>Hello</p>',
        mode: 'edit',
        onChange: () => {},
      }),
    )

    expect(markup).toContain('field-html-editor')
    expect(markup).not.toContain('<textarea')
  })

  it('renders rich text editor content area in edit mode', async () => {
    const { act, createElement } = await import('react')
    const { createRoot } = await import('react-dom/client')
    const { HtmlField } = await import('@/core/fields/Html')

    const container = document.createElement('div')
    document.body.appendChild(container)
    const root = createRoot(container)

    await act(async () => {
      root.render(
        createElement(HtmlField, {
          field: {
            name: 'bio_html',
            type: 'html',
            string: 'Bio (HTML)',
            required: false,
            readonly: false,
            store: true,
            related_model: null,
            selection: null,
          },
          value: '<p>Hello</p>',
          mode: 'edit',
          onChange: () => {},
        }),
      )
    })

    await import('@/core/fields/richText/HtmlEditor')
    await act(async () => {
      await new Promise((resolve) => {
        setTimeout(resolve, 0)
      })
    })

    expect(container.querySelector('.field-html-editor')).not.toBeNull()
    expect(container.querySelector('.field-html-editor__content')).not.toBeNull()

    root.unmount()
    container.remove()
  })

  it('renders sanitized HTML in detail mode', () => {
    const markup = renderToStaticMarkup(
      createElement(HtmlField, {
        field: {
          name: 'bio_html',
          type: 'html',
          string: 'Bio (HTML)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '<p><strong>Bold</strong></p>',
        mode: 'detail',
      }),
    )

    expect(markup).toContain('field-html')
    expect(markup).toContain('<strong>Bold</strong>')
  })

  it('strips script tags in detail mode', () => {
    const markup = renderToStaticMarkup(
      createElement(HtmlField, {
        field: {
          name: 'bio_html',
          type: 'html',
          string: 'Bio (HTML)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '<p>Safe</p><script>alert("xss")</script>',
        mode: 'detail',
      }),
    )

    expect(markup).toContain('Safe')
    expect(markup).not.toContain('<script')
    expect(markup).not.toContain('alert')
  })

  it('shows plain-text preview in list mode', () => {
    const markup = renderToStaticMarkup(
      createElement(HtmlField, {
        field: {
          name: 'bio_html',
          type: 'html',
          string: 'Bio (HTML)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '<h1>Title</h1><p>Body text</p>',
        mode: 'list',
      }),
    )

    expect(markup).toContain('field-html-preview')
    expect(markup).toContain('Title')
    expect(markup).toContain('Body text')
    expect(markup).not.toContain('<h1>')
  })

  it('shows empty placeholder for blank values', () => {
    const markup = renderToStaticMarkup(
      createElement(HtmlField, {
        field: {
          name: 'bio_html',
          type: 'html',
          string: 'Bio (HTML)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '',
        mode: 'list',
      }),
    )

    expect(markup).toContain('field-empty')
  })
})

describe('html rich text helpers', () => {
  it('sanitizeHtml removes unsafe markup', () => {
    const clean = sanitizeHtml('<p onclick="evil()">Hi</p><script>x</script>')
    expect(clean).not.toContain('onclick')
    expect(clean).not.toContain('<script')
    expect(clean).toContain('Hi')
  })

  it('sanitizeHtml preserves workspace markup attributes', () => {
    const html =
      '<a href="#" data-wikilink="Home">Home</a>' +
      '<span data-page-mention="Tasks">@Tasks</span>' +
      '<div data-embedded-database-id="12" contenteditable="false"></div>' +
      '<ul data-type="taskList"><li data-type="taskItem" data-checked="false"><p>Task</p></li></ul>' +
      '<details class="workspace-toggle"><summary>Toggle</summary><p>Hidden</p></details>'
    const clean = sanitizeHtml(html)
    expect(clean).toContain('data-wikilink="Home"')
    expect(clean).toContain('data-page-mention="Tasks"')
    expect(clean).toContain('data-embedded-database-id="12"')
    expect(clean).toContain('data-type="taskList"')
    expect(clean).toContain('data-checked="false"')
    expect(clean).toContain('<details')
    expect(clean).toContain('<summary')
  })

  it('htmlPreview strips tags and truncates', () => {
    const preview = htmlPreview('<p>' + 'word '.repeat(40) + '</p>', 20)
    expect(preview).not.toContain('<')
    expect(preview.length).toBeLessThanOrEqual(21)
  })
})
