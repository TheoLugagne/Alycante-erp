import { describe, expect, it } from 'vitest'
import {
  extractLinkedPageNames,
  extractPageMentionsFromMarkdown,
  extractWikilinksFromHtml,
  extractWikilinksFromMarkdown,
  pageMentionMarkdown,
  resolvePageNameToId,
  wikilinkHtml,
  wikilinkMarkdown,
} from '@/core/utils/wikilinks'

describe('wikilinks utils', () => {
  it('extracts markdown wikilinks with optional alias', () => {
    const content = 'See [[Home]] and [[About|company page]] for details.'
    expect(extractWikilinksFromMarkdown(content)).toEqual([
      {
        raw: '[[Home]]',
        pageName: 'Home',
        alias: null,
        start: 4,
        end: 12,
      },
      {
        raw: '[[About|company page]]',
        pageName: 'About',
        alias: 'company page',
        start: 17,
        end: 39,
      },
    ])
  })

  it('extracts markdown page mentions', () => {
    expect(extractPageMentionsFromMarkdown('Ping @Roadmap owner')).toEqual([
      {
        raw: '@Roadmap',
        pageName: 'Roadmap',
        start: 5,
        end: 13,
      },
    ])
  })

  it('extracts html wikilinks and linked page names', () => {
    const html = '<p><a href="#" data-wikilink="Home">Home</a></p>'
    expect(extractWikilinksFromHtml(html)[0]?.pageName).toBe('Home')
    expect(extractLinkedPageNames(html, 'html')).toEqual(['Home'])
  })

  it('builds wikilink and mention snippets', () => {
    expect(wikilinkMarkdown('Home')).toBe('[[Home]]')
    expect(wikilinkMarkdown('Home', 'Start here')).toBe('[[Home|Start here]]')
    expect(pageMentionMarkdown('Roadmap')).toBe('@Roadmap')
    expect(wikilinkHtml('Home')).toBe('<a href="#" data-wikilink="Home">Home</a>')
  })

  it('resolves page names case-insensitively', () => {
    expect(
      resolvePageNameToId('home', [
        { id: 1, name: 'Home' },
        { id: 2, name: 'About' },
      ]),
    ).toBe(1)
    expect(resolvePageNameToId('Missing', [{ id: 1, name: 'Home' }])).toBeNull()
  })
})
