import {
  ModelFormFields,
  ModelFormPage,
  ModelFormSaveButton,
  useModelFormContext,
} from '@/core/ModelFormPage'
import { getRegisteredSlashCommandKeys } from '@/core/fields/richText/slashCommandExecutors'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
  id: 'document.slash.command.form',
  name: 'Slash Command',
  type: 'form',
  model: 'document.slash.command',
  path: '/document/slash-commands/:id',
  api_prefix: 'document/slash/commands',
  fields: [
    'title',
    'description',
    'keywords',
    'target_content_type',
    'action_type',
    'content_html',
    'content_markdown',
    'content_text',
    'action_key',
    'editor_scope',
    'sequence',
    'active',
  ],
} as const

const METADATA_FIELDS = [
  'title',
  'description',
  'keywords',
  'target_content_type',
  'editor_scope',
  'sequence',
  'active',
] as const

function showsHtmlContent(target: unknown): boolean {
  return target === 'all' || target === 'html'
}

function showsMarkdownContent(target: unknown): boolean {
  return target === 'all' || target === 'markdown'
}

function showsTextContent(target: unknown): boolean {
  return target === 'all' || target === 'text'
}

function SlashCommandFormBody() {
  const { values } = useModelFormContext()
  const actionType = values.action_type ?? 'insert_text'
  const targetContentType = values.target_content_type ?? 'all'
  const builtinKeys = getRegisteredSlashCommandKeys()

  return (
    <>
      <ModelFormFields names={METADATA_FIELDS} />
      <ModelFormFields names={['action_type']} />

      {actionType === 'insert_text' && (
        <section className="model-form__section">
          <p className="model-form__help">
            Insert the snippet below when this command is selected. HTML uses literal markup
            (for example &lt;h1&gt;&lt;/h1&gt;) rather than editor toggles.
          </p>
          {showsHtmlContent(targetContentType) && (
            <ModelFormFields names={['content_html']} />
          )}
          {showsMarkdownContent(targetContentType) && (
            <ModelFormFields names={['content_markdown']} />
          )}
          {showsTextContent(targetContentType) && (
            <ModelFormFields names={['content_text']} />
          )}
          <ModelFormFields names={['action_key']} />
        </section>
      )}

      {actionType === 'builtin' && (
        <section className="model-form__section">
          <p className="model-form__help">
            Built-in actions run custom frontend logic registered by a module. Registered keys:
            {' '}
            {builtinKeys.length > 0 ? builtinKeys.join(', ') : 'none'}.
          </p>
          <ModelFormFields names={['action_key']} />
        </section>
      )}

      <div className="form-actions">
        <ModelFormSaveButton />
      </div>
    </>
  )
}

export default function SlashCommandForm({ page }: AddonPageProps) {
  return (
    <ModelFormPage page={page}>
      <SlashCommandFormBody />
    </ModelFormPage>
  )
}
