import { describe, expect, it } from 'vitest'
import {
  extractHeadings,
  extractHeadingsFromHtml,
  extractHeadingsFromMarkdown,
} from '@/core/components/TableOfContents/extractHeadings'

describe('TableOfContents extractHeadings', () => {
  it('extracts markdown headings h1 through h3', () => {
    const markdown = '# Overview\n\n## Setup\n\n### Details\n\nBody'
    expect(extractHeadingsFromMarkdown(markdown)).toEqual([
      { id: 'overview-0', level: 1, text: 'Overview' },
      { id: 'setup-1', level: 2, text: 'Setup' },
      { id: 'details-2', level: 3, text: 'Details' },
    ])
  })

  it('extracts html headings and strips inline tags', () => {
    const html = '<h1>Overview</h1><p>Intro</p><h2><strong>Setup</strong></h2>'
    expect(extractHeadingsFromHtml(html)).toEqual([
      { id: 'overview-0', level: 1, text: 'Overview' },
      { id: 'setup-1', level: 2, text: 'Setup' },
    ])
  })

  it('routes by content type', () => {
    expect(extractHeadings('# Title', 'markdown')[0]?.text).toBe('Title')
    expect(extractHeadings('<h1>Title</h1>', 'html')[0]?.text).toBe('Title')
    expect(extractHeadings('plain text', 'text')).toEqual([])
  })
})
