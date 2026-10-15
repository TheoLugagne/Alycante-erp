// @vitest-environment jsdom

import { act, createElement, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useWorkspaceBrowserActions } from '@addons/workspace/workspaceBrowserActions'
import { useWorkspacePdfBody } from '@addons/workspace/workspaceDocumentBody'
import { WorkspacePdfBrowserTools } from '@addons/workspace_pdf/WorkspaceBrowserExtension'
import { WorkspacePdfDocument } from '@addons/workspace_pdf/WorkspacePdfDocument'
import WorkspacePdfViewer, {
  pageDefinition as viewerPage,
} from '@addons/workspace_pdf/WorkspacePdfViewer'

const dedupedFetchJsonMock = vi.fn()
const fetchMock = vi.fn()

vi.mock('@/core/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/api')>()
  return {
    ...actual,
    dedupedFetchJson: (...args: unknown[]) => dedupedFetchJsonMock(...args),
  }
})

vi.mock('@/core/ModelFormPage', () => ({
  useModelFormContext: () => ({
    values: { name: 'spec.pdf', content_type: 'pdf' },
  }),
}))

function BrowserToolbar() {
  const actions = useWorkspaceBrowserActions()
  return createElement(
    'div',
    { className: 'workspace-view-bar__extra' },
    ...actions.map((action) => createElement(action.Component, { key: action.id })),
    createElement('button', { type: 'button' }, 'Hide panels'),
  )
}

function LocationProbe() {
  const location = useLocation()
  return createElement('div', { 'data-testid': 'path' }, `${location.pathname}${location.search}`)
}

async function renderInRouter(node: ReactNode, initialEntry = '/') {
  const container = document.createElement('div')
  document.body.appendChild(container)
  const root = createRoot(container)

  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [initialEntry] }, node))
  })

  return {
    container,
    async unmount() {
      await act(async () => {
        root.unmount()
      })
      container.remove()
    },
  }
}

function browserRoutes(initialEntry: string) {
  return renderInRouter(
    createElement(
      Routes,
      null,
      createElement(Route, {
        path: '/workspace/workspaces/:id/browse',
        element: createElement(
          'div',
          null,
          createElement(WorkspacePdfBrowserTools),
          createElement(LocationProbe),
        ),
      }),
      createElement(Route, {
        path: '/workspace/workspaces/:id/pdf/:documentId',
        element: createElement(LocationProbe),
      }),
    ),
    initialEntry,
  )
}

async function flush() {
  await act(async () => {
    await Promise.resolve()
  })
}

describe('workspace PDF UI', () => {
  beforeEach(() => {
    dedupedFetchJsonMock.mockReset()
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
    document.body.replaceChildren()
    dedupedFetchJsonMock.mockImplementation(async (url: string) => {
      if (String(url).includes('/sidebar/')) {
        return { can_manage: true, tree: [], favorites: [], recents: [] }
      }
      return { id: 9, name: 'spec.pdf', content_type: 'markdown', workspace_id: 3 }
    })
  })

  it('places Import PDF beside Hide panels', async () => {
    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/workspace/workspaces/:id/browse',
          element: createElement(BrowserToolbar),
        }),
      ),
      '/workspace/workspaces/3/browse',
    )
    await flush()

    const labels = [...container.querySelectorAll('button')].map((button) => button.textContent)
    expect(labels).toEqual(['Import PDF', 'Hide panels'])
    await unmount()
  })

  it('imports a PDF and selects the new page', async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({ id: 9, name: 'spec.pdf', content_type: 'pdf', workspace_id: 3 }),
    })
    dedupedFetchJsonMock.mockImplementation(async (url: string) => {
      if (String(url).includes('/sidebar/')) {
        return { can_manage: true, tree: [{ id: 9, children: [] }], favorites: [], recents: [] }
      }
      return { id: 9, name: 'spec.pdf', content_type: 'pdf', workspace_id: 3 }
    })

    const { container, unmount } = await browserRoutes('/workspace/workspaces/3/browse')
    await flush()

    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['%PDF-1.4'], 'spec.pdf', { type: 'application/pdf' })
    await act(async () => {
      Object.defineProperty(input, 'files', { configurable: true, value: [file] })
      input.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await flush()
    await flush()

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/workspace_pdf/workspaces/3/import/')
    expect(init.method).toBe('POST')
    expect(init.body).toBeInstanceOf(FormData)
    expect((init.body as FormData).get('file')).toBe(file)
    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe(
      '/workspace/workspaces/3/browse?page=9',
    )
    await unmount()
  })

  it('hides import when the user cannot manage the workspace', async () => {
    dedupedFetchJsonMock.mockResolvedValue({ can_manage: false, tree: [], favorites: [], recents: [] })

    const { container, unmount } = await browserRoutes('/workspace/workspaces/3/browse')
    await flush()

    expect(container.textContent).not.toContain('Import PDF')
    await unmount()
  })

  it('keeps a PDF page in the workspace browser', async () => {
    dedupedFetchJsonMock.mockImplementation(async (url: string) => {
      if (String(url).includes('/sidebar/')) {
        return { can_manage: false, tree: [], favorites: [], recents: [] }
      }
      return { id: 9, name: 'spec.pdf', content_type: 'pdf' }
    })

    const { container, unmount } = await browserRoutes('/workspace/workspaces/3/browse?page=9')
    await flush()
    await flush()

    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe(
      '/workspace/workspaces/3/browse?page=9',
    )
    await unmount()
  })

  it('leaves markdown pages in the workspace browser', async () => {
    const { container, unmount } = await browserRoutes('/workspace/workspaces/3/browse?page=4')
    await flush()
    await flush()

    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe(
      '/workspace/workspaces/3/browse?page=4',
    )
    await unmount()
  })

  it('shows a PDF in the workspace document area', async () => {
    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/workspace/workspaces/:id/browse',
          element: createElement(WorkspacePdfDocument, { documentId: 9 }),
        }),
      ),
      '/workspace/workspaces/3/browse?page=9',
    )

    const frame = container.querySelector('iframe')
    expect(frame?.getAttribute('src')).toBe('/api/workspace_pdf/workspaces/3/documents/9/file/')
    expect(frame?.getAttribute('title')).toBe('spec.pdf')
    expect(frame?.style.colorScheme).toBe('light')
    expect(container.querySelector('.document-editor')).not.toBeNull()
    expect(container.querySelector('.workspace-pdf-document__frame')).not.toBeNull()
    await unmount()
  })

  it('calls the registered PDF body as a function', async () => {
    function PdfBodyProbe() {
      const renderPdf = useWorkspacePdfBody()
      if (typeof renderPdf !== 'function') {
        return createElement('p', null, 'missing')
      }
      return renderPdf(9)
    }

    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/workspace/workspaces/:id/browse',
          element: createElement(PdfBodyProbe),
        }),
      ),
      '/workspace/workspaces/3/browse?page=9',
    )

    expect(container.querySelector('iframe')?.getAttribute('src')).toBe(
      '/api/workspace_pdf/workspaces/3/documents/9/file/',
    )
    await unmount()
  })

  it('keeps the registered PDF renderer callable', async () => {
    function PdfBodyProbe() {
      const renderPdf = useWorkspacePdfBody()
      if (typeof renderPdf !== 'function') {
        return createElement('p', null, 'missing')
      }
      return renderPdf(9)
    }

    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/workspace/workspaces/:id/browse',
          element: createElement(PdfBodyProbe),
        }),
      ),
      '/workspace/workspaces/3/browse?page=9',
    )
    await flush()

    expect(container.textContent).not.toContain('missing')
    expect(container.querySelector('iframe')?.getAttribute('src')).toBe(
      '/api/workspace_pdf/workspaces/3/documents/9/file/',
    )
    await unmount()
  })

  it('returns the legacy PDF page to the workspace browser', async () => {
    expect(viewerPage).toMatchObject({
      id: 'workspace_pdf.viewer',
      path: '/workspace/workspaces/:id/pdf/:documentId',
    })

    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/workspace/workspaces/:id/pdf/:documentId',
          element: createElement(WorkspacePdfViewer, {
            page: {
              page_id: viewerPage.id,
              type: 'list',
              path: viewerPage.path,
              addon: 'workspace_pdf',
              name: 'PDF',
            },
          }),
        }),
        createElement(Route, {
          path: '/workspace/workspaces/:id/browse',
          element: createElement(LocationProbe),
        }),
      ),
      '/workspace/workspaces/3/pdf/9',
    )
    await flush()

    expect(container.querySelector('iframe')).toBeNull()
    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe(
      '/workspace/workspaces/3/browse?page=9',
    )
    await unmount()
  })
})
