// @vitest-environment jsdom

import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { MarkdownField } from '@/core/fields/Markdown'
import { markdownPreview } from '@/core/fields/richText/plainTextPreview'

describe('MarkdownField', () => {
  it('renders editor wrapper in edit mode', () => {
    const markup = renderToStaticMarkup(
      createElement(MarkdownField, {
        field: {
          name: 'bio_md',
          type: 'markdown',
          string: 'Bio (Markdown)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '# Hello',
        mode: 'edit',
        onChange: () => {},
      }),
    )

    expect(markup).toContain('field-markdown-editor')
    expect(markup).toContain('<textarea')
  })

  it('renders formatted markdown in detail mode', () => {
    const markup = renderToStaticMarkup(
      createElement(MarkdownField, {
        field: {
          name: 'bio_md',
          type: 'markdown',
          string: 'Bio (Markdown)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '**Bold** text',
        mode: 'detail',
      }),
    )

    expect(markup).toContain('field-markdown')
    expect(markup).toContain('<strong>Bold</strong>')
  })

  it('renders a single newline as a line break in detail mode', () => {
    const markup = renderToStaticMarkup(
      createElement(MarkdownField, {
        field: {
          name: 'bio_md',
          type: 'markdown',
          string: 'Bio (Markdown)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: 'first line\nsecond line',
        mode: 'detail',
      }),
    )

    expect(markup).toContain('<br')
    expect(markup).toContain('first line')
    expect(markup).toContain('second line')
    expect(markup).not.toContain('first line second line')
  })

  it('keeps single newlines as line breaks in detail mode', () => {
    const markup = renderToStaticMarkup(
      createElement(MarkdownField, {
        field: {
          name: 'bio_md',
          type: 'markdown',
          string: 'Bio (Markdown)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '(λx.x x) (λy.y)\n(λf.λx.f (f x))',
        mode: 'detail',
      }),
    )

    expect(markup).toContain('<br')
    expect(markup).not.toContain('(λy.y) (λf')
  })

  it('does not render embedded HTML from markdown source', () => {
    const markup = renderToStaticMarkup(
      createElement(MarkdownField, {
        field: {
          name: 'bio_md',
          type: 'markdown',
          string: 'Bio (Markdown)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '<script>alert("xss")</script>',
        mode: 'detail',
      }),
    )

    expect(markup).not.toContain('<script')
    expect(markup).toContain('&lt;script&gt;')
  })

  it('shows plain-text preview in list mode', () => {
    const markup = renderToStaticMarkup(
      createElement(MarkdownField, {
        field: {
          name: 'bio_md',
          type: 'markdown',
          string: 'Bio (Markdown)',
          required: false,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
        value: '# Title\n\nBody text',
        mode: 'list',
      }),
    )

    expect(markup).toContain('field-markdown-preview')
    expect(markup).toContain('Title Body text')
    expect(markup).not.toContain('<h1>')
  })

  it('shows empty placeholder for blank values', () => {
    const markup = renderToStaticMarkup(
      createElement(MarkdownField, {
        field: {
          name: 'bio_md',
          type: 'markdown',
          string: 'Bio (Markdown)',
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

describe('markdown rich text helpers', () => {
  it('markdownPreview simplifies markdown for list cells', () => {
    const preview = markdownPreview('# Heading\n\n**Bold** and [link](https://example.com)')
    expect(preview).toBe('Heading Bold and link')
  })
})
