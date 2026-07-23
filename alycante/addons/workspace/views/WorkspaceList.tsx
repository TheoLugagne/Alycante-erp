import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { dedupedFetchJson } from '@/core/api'
import { FieldCell, fieldLabel, useModelFields } from '@/core/fields'
import { createPathForListPage } from '@/core/formValues'
import { useCreatePathForModel } from '@/core/PagePathsContext'
import { ActionBar } from '@/core/templates'
import type { AddonPageProps, ModelRecord } from '@/core/types'
import { WorkspaceViewSwitcher } from './WorkspaceViewSwitcher'
import { workspaceBrowserPath } from './workspacePaths'

export const pageDefinition = {
  id: 'workspace.workspace.list',
  name: 'Workspaces',
  type: 'list',
  model: 'workspace.workspace',
  path: '/workspace/workspaces',
  fields: ['name', 'description'],
} as const

export default function WorkspaceList({ page }: AddonPageProps) {
  const { t } = useTranslation()
  const [rows, setRows] = useState<ModelRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const fields = page.fields ?? []
  const { fieldsByName } = useModelFields(page.model)
  const createPathFromRegistry = useCreatePathForModel(page.model)
  const createPath = createPathForListPage(page, createPathFromRegistry)

  const loadRows = useCallback(
    async (refresh = false) => {
      if (!page.api_route) {
        setError(t('errors.noApiRoute'))
        setLoading(false)
        return
      }

      if (refresh) {
        setRefreshing(true)
      } else {
        setLoading(true)
        setError(null)
      }

      try {
        const data = await dedupedFetchJson<ModelRecord[]>(page.api_route)
        setRows(data)
        setError(null)
      } catch (err) {
        setError(err instanceof Error ? err.message : t('errors.failedLoadRecords'))
      } finally {
        if (refresh) {
          setRefreshing(false)
        } else {
          setLoading(false)
        }
      }
    },
    [page.api_route, t],
  )

  useEffect(() => {
    void loadRows()
  }, [loadRows])

  if (loading) {
    return <p className="page-status">{t('status.loading')}</p>
  }

  return (
    <div className="workspace-page workspace-list-page">
      <header className="workspace-shell-header">
        <div className="workspace-shell-header__intro">
          <h1 className="workspace-shell-header__title">Workspaces</h1>
          <p className="workspace-shell-header__subtitle">
            Open a workspace in the browser, graph, or settings view
          </p>
        </div>
        <ActionBar
          createPath={createPath}
          createEnabled={page.create !== false}
          onRefresh={() => void loadRows(true)}
          refreshing={refreshing}
        />
      </header>

      {error ? <p className="page-status page-status--error">{error}</p> : null}

      {rows.length === 0 ? (
        <p className="page-status">{t('status.noRecords')}</p>
      ) : (
        <div className="model-table-wrap workspace-list-page__table-wrap">
          <table className="model-table workspace-list-page__table">
            <thead>
              <tr>
                <th className="model-table__id-heading">{t('table.id')}</th>
                {fields.map((field) => (
                  <th key={field}>{fieldLabel(field, fieldsByName)}</th>
                ))}
                <th className="workspace-list-page__views-heading">Views</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => {
                const recordId = row.id
                const browserPath = recordId == null ? null : workspaceBrowserPath(recordId)

                return (
                  <tr key={String(recordId ?? JSON.stringify(row))}>
                    <td className="model-table__id-cell">
                      {browserPath ? (
                        <Link to={browserPath} state={{ record: row }}>
                          {recordId}
                        </Link>
                      ) : (
                        recordId
                      )}
                    </td>
                    {fields.map((field) => (
                      <td key={field}>
                        <FieldCell
                          fieldName={field}
                          value={row[field]}
                          mode="list"
                          fieldsByName={fieldsByName}
                        />
                      </td>
                    ))}
                    <td className="workspace-list-page__views-cell">
                      {recordId != null ? (
                        <WorkspaceViewSwitcher
                          workspaceId={recordId}
                          className="workspace-view-bar--table-cell"
                        />
                      ) : null}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
