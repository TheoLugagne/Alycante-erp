import { createElement, type ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import {
  applyPatches,
  createDefaultPatchVisibility,
  resolveExtensionPatches,
} from '@/core/viewInheritance/applyPatches'
import type { PageExtensionModule, ResolvedViewPatch } from '@/core/viewInheritance/types'

function ActionBar() {
  return createElement('div', { className: 'action-bar' }, 'Actions')
}
ActionBar.displayName = 'ActionBar'

function Banner() {
  return createElement('p', { className: 'banner' }, 'Banner')
}

function Panel() {
  return createElement('div', { className: 'panel' }, 'Panel')
}

function sampleTree(): ReactElement {
  return createElement(
    'div',
    { id: 'page-root', className: 'page' },
    createElement('nav', { className: 'parameters-nav' }),
    createElement(
      'div',
      { className: 'parameters-page__content' },
      createElement('table', { className: 'model-table' }, 'rows'),
    ),
    createElement(ActionBar),
  )
}

function patch(
  overrides: Partial<ResolvedViewPatch> & Pick<ResolvedViewPatch, 'target' | 'position'>,
): ResolvedViewPatch {
  return {
    pageId: 'test.extension',
    addon: 'test',
    ...overrides,
  }
}

function renderPatched(
  tree: ReactElement,
  patches: ResolvedViewPatch[],
  options?: { activeSectionId?: string | null },
): string {
  return renderToStaticMarkup(applyPatches(tree, patches, options))
}

describe('applyPatches xpath targeting', () => {
  it('matches HTML nodes by tag and className token', () => {
    const markup = renderPatched(sampleTree(), [
      patch({
        target: "//table[contains(@class,'model-table')]",
        position: 'before',
        Component: Banner,
      }),
    ])

    expect(markup).toMatch(/<p class="banner">Banner<\/p><table class="model-table">/)
  })

  it('matches HTML nodes by id', () => {
    const markup = renderPatched(sampleTree(), [
      patch({
        target: "//div[@id='page-root']",
        position: 'inside',
        Component: Panel,
      }),
    ])

    expect(markup).toContain('<div class="panel">Panel</div>')
    expect(markup.indexOf('page-root')).toBeLessThan(markup.indexOf('panel'))
  })

  it('matches HTML nodes by data-view attribute', () => {
    const tree = createElement('aside', { 'data-view': 'sidebar' }, 'nav')
    const markup = renderPatched(tree, [
      patch({
        target: "//aside[@data-view='sidebar']",
        position: 'inside',
        Component: Panel,
      }),
    ])

    expect(markup).toBe('<aside data-view="sidebar">nav<div class="panel">Panel</div></aside>')
  })

  it('matches terminal component nodes by displayName', () => {
    const markup = renderPatched(sampleTree(), [
      patch({
        target: '//ActionBar',
        position: 'before',
        Component: Banner,
      }),
    ])

    expect(markup).toMatch(/<p class="banner">Banner<\/p><div class="action-bar">Actions<\/div>/)
  })

  it('supports composed xpath paths through HTML ancestors', () => {
    const markup = renderPatched(sampleTree(), [
      patch({
        target: "//div[contains(@class,'parameters-page__content')]//table",
        position: 'after',
        Component: Banner,
      }),
    ])

    expect(markup).toMatch(/<\/table><p class="banner">Banner<\/p>/)
  })
})

describe('applyPatches positions', () => {
  it('inserts before and after siblings', () => {
    const beforeMarkup = renderPatched(sampleTree(), [
      patch({ target: '//ActionBar', position: 'before', Component: Banner }),
    ])
    const afterMarkup = renderPatched(sampleTree(), [
      patch({ target: '//ActionBar', position: 'after', Component: Banner }),
    ])

    expect(beforeMarkup).toMatch(/Banner<\/p><div class="action-bar">/)
    expect(afterMarkup).toMatch(/<\/div><p class="banner">Banner<\/p><\/div>$/)
  })

  it('replaces and removes matched nodes', () => {
    const replaced = renderPatched(sampleTree(), [
      patch({ target: '//ActionBar', position: 'replace', Component: Banner }),
    ])
    const removed = renderPatched(sampleTree(), [
      patch({ target: '//ActionBar', position: 'remove' }),
    ])

    expect(replaced).toContain('<p class="banner">Banner</p>')
    expect(replaced).not.toContain('action-bar')
    expect(removed).not.toContain('action-bar')
  })

  it('merges attributes onto matched nodes', () => {
    const markup = renderPatched(sampleTree(), [
      patch({
        target: "//table[contains(@class,'model-table')]",
        position: 'attributes',
        attributes: { 'data-highlight': 'true' },
      }),
    ])

    expect(markup).toContain('data-highlight="true"')
  })

  it('appends inside HTML containers', () => {
    const markup = renderPatched(sampleTree(), [
      patch({
        target: "//nav[contains(@class,'parameters-nav')]",
        position: 'inside',
        Component: Panel,
      }),
    ])

    expect(markup).toMatch(/<nav class="parameters-nav"><div class="panel">Panel<\/div><\/nav>/)
  })
})

describe('applyPatches guardrails', () => {
  it('rejects piercing inside a component target', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const markup = renderPatched(sampleTree(), [
      patch({
        target: '//ActionBar//button',
        position: 'before',
        Component: Banner,
      }),
    ])

    expect(markup).not.toContain('banner')
    expect(warn).toHaveBeenCalledWith(
      expect.stringContaining('Cannot traverse inside component "ActionBar"'),
    )
    warn.mockRestore()
  })

  it('warns when a target matches zero nodes', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    renderPatched(sampleTree(), [
      patch({
        target: "//section[@id='missing']",
        position: 'before',
        Component: Banner,
      }),
    ])

    expect(warn).toHaveBeenCalledWith(
      expect.stringContaining('matched 0 nodes'),
    )
    warn.mockRestore()
  })

  it('warns and uses the first match when several nodes match', () => {
    const tree = createElement(
      'div',
      null,
      createElement('span', { className: 'chip' }, 'one'),
      createElement('span', { className: 'chip' }, 'two'),
    )
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const markup = renderPatched(tree, [
      patch({
        target: "//span[contains(@class,'chip')]",
        position: 'before',
        Component: Banner,
      }),
    ])

    expect(markup).toMatch(/^<div><p class="banner">Banner<\/p><span class="chip">one<\/span>/)
    expect(warn).toHaveBeenCalledWith(
      expect.stringContaining('matched 2 nodes'),
    )
    warn.mockRestore()
  })
})

describe('applyPatches ordering and visibility', () => {
  it('applies multiple patches in sequence order', () => {
    function First() {
      return createElement('span', { className: 'first' }, '1')
    }
    function Second() {
      return createElement('span', { className: 'second' }, '2')
    }

    const patches = resolveExtensionPatches([
      {
        pageId: 'ext.late',
        addon: 'test',
        inherit: 'base.page',
        depth: 1,
        sequence: 10,
        viewPatches: [
          {
            target: "//table[contains(@class,'model-table')]",
            position: 'before',
            component: 'First',
            sequence: 20,
          },
        ],
        module: { First },
      },
      {
        pageId: 'ext.early',
        addon: 'test',
        inherit: 'base.page',
        depth: 1,
        sequence: 10,
        viewPatches: [
          {
            target: "//table[contains(@class,'model-table')]",
            position: 'before',
            component: 'Second',
            sequence: 10,
          },
        ],
        module: { Second },
      },
    ])

    const markup = renderPatched(sampleTree(), patches)

    expect(markup.indexOf('second')).toBeLessThan(markup.indexOf('first'))
  })

  it('filters section-scoped patches by activeSectionId', () => {
    const isPatchVisible = createDefaultPatchVisibility('general')
    const markup = renderToStaticMarkup(
      applyPatches(
        sampleTree(),
        [
          patch({
            target: "//div[contains(@class,'parameters-page__content')]",
            position: 'inside',
            sectionId: 'general',
            Component: Panel,
          }),
          patch({
            target: "//div[contains(@class,'parameters-page__content')]",
            position: 'inside',
            sectionId: 'security',
            Component: Banner,
          }),
        ],
        { isPatchVisible },
      ),
    )

    expect(markup).toContain('panel')
    expect(markup).not.toContain('banner')
  })
})

describe('resolveExtensionPatches', () => {
  it('resolves named components and sorts patches from transitive extensions', () => {
    const extensions: PageExtensionModule[] = [
      {
        pageId: 'base.child',
        addon: 'addon_b',
        inherit: 'base.mid',
        depth: 2,
        sequence: 10,
        viewPatches: [
          {
            target: "//table[contains(@class,'model-table')]",
            position: 'after',
            component: 'ChildBanner',
          },
        ],
        module: { ChildBanner: Banner },
      },
      {
        pageId: 'base.mid',
        addon: 'addon_a',
        inherit: 'base.page',
        depth: 1,
        sequence: 10,
        viewPatches: [
          {
            target: "//table[contains(@class,'model-table')]",
            position: 'before',
            component: 'MidBanner',
          },
        ],
        module: { MidBanner: Banner },
      },
    ]

    const patches = resolveExtensionPatches(extensions)
    expect(patches).toHaveLength(2)
    expect(patches[0].pageId).toBe('base.mid')
    expect(patches[1].pageId).toBe('base.child')
    expect(patches[0].Component).toBe(Banner)
  })

  it('does not attach default export to metadata-only sidebar patches', () => {
    function GeneralPanel() {
      return createElement('div', { className: 'panel' }, 'General')
    }

    const patches = resolveExtensionPatches([
      {
        pageId: 'core.parameters.general',
        addon: 'core',
        inherit: 'core.parameters',
        depth: 1,
        sequence: 10,
        viewPatches: [
          {
            target: "//nav[contains(@class,'parameters-nav')]",
            position: 'inside',
            sectionId: 'general',
            label: 'General',
          },
          {
            target: "//div[contains(@class,'parameters-page__content')]",
            position: 'inside',
            sectionId: 'general',
          },
        ],
        module: { default: GeneralPanel },
      },
    ])

    expect(patches[0].Component).toBeUndefined()
    expect(patches[1].Component).toBe(GeneralPanel)
  })
})
