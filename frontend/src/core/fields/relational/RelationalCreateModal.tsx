import { useCallback, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { createPortal } from 'react-dom'
import { Modal } from '../../components/Modal'
import { ModelProvider } from '../../ModelContext'
import {
  ModelFormFields,
  ModelFormSaveButton,
  ModelFormShell,
  useModelFormContext,
} from '../../ModelFormPage'
import { savedRecordToRelationalRef, type PickerCreateNavigationState, type PickerReturnState } from '../../formValues'
import type { ModelRecord, PageDefinition } from '../../types'
import type { RelationalRef } from '../types'

export interface RelationalCreateModalProps {
  page: PageDefinition
  title: string
  createPath: string
  returnContext: PickerReturnState
  initialValues?: ModelRecord
  onClose: () => void
  onCreated: (record: RelationalRef) => void
}

function RelationalCreateModalFormError() {
  const { error } = useModelFormContext()
  if (!error) {
    return null
  }
  return <p className="page-status page-status--error">{error}</p>
}

function RelationalCreateModalExtendButton({
  createPath,
  returnContext,
  onClose,
}: {
  createPath: string
  returnContext: PickerReturnState
  onClose: () => void
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { values } = useModelFormContext()

  const handleExtend = useCallback(() => {
    onClose()
    navigate(createPath, {
      state: {
        ...returnContext,
        initialValues: values,
      } satisfies PickerCreateNavigationState,
    })
  }, [createPath, navigate, onClose, returnContext, values])

  return (
    <button
      type="button"
      className="modal__extend"
      aria-label={t('modal.extend')}
      title={t('modal.extend')}
      onClick={handleExtend}
    >
      ⤢
    </button>
  )
}

function RelationalCreateModalPortal({ children }: { children: ReactNode }) {
  return createPortal(children, document.body)
}

export function RelationalCreateModal({
  page,
  title,
  createPath,
  returnContext,
  initialValues,
  onClose,
  onCreated,
}: RelationalCreateModalProps) {
  const { t } = useTranslation()

  const handleAfterSave = useCallback(
    (saved: ModelRecord) => {
      onCreated(savedRecordToRelationalRef(saved, page))
      onClose()
    },
    [onClose, onCreated, page],
  )

  const modelId = page.model ?? page.page_id
  const modelName = page.name ?? page.page_id

  return (
    <RelationalCreateModalPortal>
      <ModelProvider id={modelId} name={modelName}>
        <ModelFormShell
          page={page}
          recordIdOverride="new"
          initialValues={initialValues}
          afterSave={handleAfterSave}
        >
          <Modal
            title={title}
            onClose={onClose}
            headerActions={
              <RelationalCreateModalExtendButton
                createPath={createPath}
                returnContext={returnContext}
                onClose={onClose}
              />
            }
            footer={
              <div className="search__actions">
                <div className="search__actions-main">
                  <button type="button" onClick={onClose}>
                    {t('actions.cancel')}
                  </button>
                  <ModelFormSaveButton />
                </div>
              </div>
            }
          >
            <RelationalCreateModalFormError />
            <ModelFormFields />
          </Modal>
        </ModelFormShell>
      </ModelProvider>
    </RelationalCreateModalPortal>
  )
}
