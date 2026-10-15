// @vitest-environment jsdom

import { act, createElement, type ReactElement, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DocumentEditorBody } from '@/core/components/DocumentEditor/DocumentEditor'
import { ModelFormPage } from '@/core/ModelFormPage'
import { ModelListPage } from '@/core/ModelListPage'
import { applyPatches } from '@/core/viewInheritance/applyPatches'
import type { PageDefinition } from '@/core/types'
import {
  ImportPdfButton,
  viewPatches as listPatches,
} from '@addons/document_pdf/DocumentListExtension'
import {
  PdfFormRedirect,
  viewPatches as formPatches,
} from '@addons/document_pdf/DocumentFormExtension'
import PdfViewer, { pageDefinition as viewerPage } from '@addons/document_pdf/PdfViewer'

const dedupedFetchJsonMock = vi.fn()
const fetchMock = vi.fn()

vi.mock('@/core/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/api')>()
  return {
    ...actual,
    dedupedFetchJson: (...args: unknown[]) => dedupedFetchJsonMock(...args),
  }
})

vi.mock('@/core/ModelFormPage', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/core/ModelFormPage')>()
  return {
    ...actual,
    useModelFormContext: () => ({
    values: {
      name: 'Notes',
      content_type: 'html',
      content_html: '<p>Hi</p>',
    },
    fieldsByName: new Map([
      [
        'name',
        {
          name: 'name',
          type: 'char',
          string: 'Name',
          required: true,
          readonly: false,
          store: true,
          related_model: null,
          selection: null,
        },
      ],
      [
        'content_type',
        {
          name: 'content_type',
          type: 'selection',
          string: 'Content type',
          required: true,
          readonly: false,
          store: true,
          related_model: null,
          selection: [
            { value: 'html', label: 'HTML' },
            { value: 'markdown', label: 'Markdown' },
            { value: 'text', label: 'Text' },
            { value: 'pdf', label: 'PDF' },
          ],
        },
      ],
    ]),
    setFieldValue: () => {},
    fieldErrors: {},
      error: null,
    }),
    ModelFormSaveButton: () => null,
  }
})

const editorPage = {
  page_id: 'document.document.create',
  type: 'form',
  path: '/document/documents/new',
  addon: 'document',
  model: 'document.document',
} as PageDefinition

function PathProbe() {
  const { pathname } = useLocation()
  return createElement('div', { 'data-testid': 'path' }, pathname)
}

async function renderInRouter(node: ReactNode, initialEntry: string | { pathname: string; state?: unknown } = '/') {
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

describe('document PDF UI', () => {
  beforeEach(() => {
    dedupedFetchJsonMock.mockReset()
    fetchMock.mockReset()
    vi.stubGlobal('fetch', fetchMock)
    document.body.replaceChildren()
  })

  it('patches the import control before ModelListPage', () => {
    expect(ModelListPage.displayName).toBe('ModelListPage')
    expect(listPatches).toEqual([
      {
        target: '//ModelListPage',
        position: 'before',
        component: 'ImportPdfButton',
      },
    ])

    function ListPage() {
      return createElement('section', null, 'documents')
    }
    ListPage.displayName = 'ModelListPage'

    const markup = renderToStaticMarkup(
      applyPatches(createElement(ListPage), [
        {
          ...listPatches[0],
          pageId: 'document_pdf.document.list.import',
          addon: 'document_pdf',
          Component: () => createElement('p', null, 'Import PDF'),
        },
      ]) as ReactElement,
    )

    expect(markup.indexOf('Import PDF')).toBeGreaterThanOrEqual(0)
    expect(markup.indexOf('Import PDF')).toBeLessThan(markup.indexOf('documents'))
  })

  it('posts the selected file and opens the viewer', async () => {
    fetchMock.mockResolvedValue({
      ok: true,
      json: async () => ({ id: 7, name: 'notes.pdf', content_type: 'pdf' }),
    })

    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/',
          element: createElement(ImportPdfButton),
        }),
        createElement(Route, {
          path: '/document/pdf/:id',
          element: createElement(PathProbe),
        }),
      ),
    )

    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['%PDF-1.4'], 'notes.pdf', { type: 'application/pdf' })
    await act(async () => {
      Object.defineProperty(input, 'files', { configurable: true, value: [file] })
      input.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await act(async () => {
      await Promise.resolve()
    })

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/document_pdf/import/')
    expect(init.method).toBe('POST')
    expect(init.body).toBeInstanceOf(FormData)
    expect((init.body as FormData).get('file')).toBe(file)
    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe('/document/pdf/7')

    await unmount()
  })

  it('shows the import error and stays on the list', async () => {
    fetchMock.mockResolvedValue({
      ok: false,
      status: 400,
      json: async () => ({ error: 'Only PDF files can be imported.' }),
    })

    const { container, unmount } = await renderInRouter(createElement(ImportPdfButton))
    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['hello'], 'notes.txt', { type: 'text/plain' })

    await act(async () => {
      Object.defineProperty(input, 'files', { configurable: true, value: [file] })
      input.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await act(async () => {
      await Promise.resolve()
    })

    expect(container.textContent).toContain('Only PDF files can be imported.')
    expect(container.querySelector('[data-testid="path"]')).toBeNull()
    await unmount()
  })

  it('redirects PDF records off the text editor', async () => {
    expect(ModelFormPage.displayName).toBe('ModelFormPage')
    expect(formPatches[0]).toMatchObject({
      target: '//ModelFormPage',
      position: 'before',
      component: 'PdfFormRedirect',
    })

    dedupedFetchJsonMock.mockResolvedValue({ id: 4, content_type: 'pdf', name: 'spec.pdf' })

    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/document/documents/:id',
          element: createElement(PdfFormRedirect),
        }),
        createElement(Route, {
          path: '/document/pdf/:id',
          element: createElement(PathProbe),
        }),
      ),
      '/document/documents/4',
    )

    await act(async () => {
      await Promise.resolve()
    })

    expect(dedupedFetchJsonMock).toHaveBeenCalledWith('/api/document/documents/4/')
    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe('/document/pdf/4')
    await unmount()
  })

  it('opens the viewer immediately when the list row is a PDF', async () => {
    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/document/documents/:id',
          element: createElement(PdfFormRedirect),
        }),
        createElement(Route, {
          path: '/document/pdf/:id',
          element: createElement(PathProbe),
        }),
      ),
      {
        pathname: '/document/documents/4',
        state: { record: { id: 4, content_type: 'pdf', name: 'spec.pdf' } },
      },
    )

    await act(async () => {
      await Promise.resolve()
    })

    expect(dedupedFetchJsonMock).not.toHaveBeenCalled()
    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe('/document/pdf/4')
    await unmount()
  })

  it('leaves HTML documents on the text editor', async () => {
    dedupedFetchJsonMock.mockResolvedValue({ id: 2, content_type: 'html', name: 'Notes' })

    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/document/documents/:id',
          element: createElement(
            'div',
            null,
            createElement(PdfFormRedirect),
            createElement(PathProbe),
          ),
        }),
        createElement(Route, {
          path: '/document/pdf/:id',
          element: createElement(PathProbe),
        }),
      ),
      {
        pathname: '/document/documents/2',
        state: { record: { id: 2, content_type: 'html' } },
      },
    )

    await act(async () => {
      await Promise.resolve()
    })

    expect(dedupedFetchJsonMock).not.toHaveBeenCalled()
    expect(container.querySelector('[data-testid="path"]')?.textContent).toBe('/document/documents/2')
    await unmount()
  })

  it('streams the PDF in an iframe', async () => {
    expect(viewerPage).toMatchObject({
      id: 'document_pdf.viewer',
      path: '/document/pdf/:id',
    })
    dedupedFetchJsonMock.mockResolvedValue({
      id: 7,
      name: 'notes.pdf',
      content_type: 'pdf',
    })

    const { container, unmount } = await renderInRouter(
      createElement(
        Routes,
        null,
        createElement(Route, {
          path: '/document/pdf/:id',
          element: createElement(PdfViewer, {
            page: {
              page_id: viewerPage.id,
              type: 'list',
              path: viewerPage.path,
              addon: 'document_pdf',
              name: 'PDF',
            },
          }),
        }),
      ),
      '/document/pdf/7',
    )

    await act(async () => {
      await Promise.resolve()
    })

    const frame = container.querySelector('iframe')
    expect(frame?.getAttribute('src')).toBe('/api/document_pdf/documents/7/file/')
    expect(frame?.getAttribute('title')).toBe('notes.pdf')
    expect(frame?.style.colorScheme).toBe('light')
    expect(container.textContent).toContain('notes.pdf')
    await unmount()
  })

  it('does not offer PDF in the document settings dropdown', async () => {
    const { container, unmount } = await renderInRouter(
      createElement(DocumentEditorBody, {
        page: editorPage,
        requireSettingsFirst: true,
      }),
    )

    const select = document.body.querySelector('select.field-input--selection')
    const options = [...(select?.querySelectorAll('option') ?? [])].map((option) => option.textContent)
    expect(document.body.textContent).toContain('New document')
    expect(options).toEqual(['—', 'HTML', 'Markdown', 'Text'])
    await unmount()
  })
})
