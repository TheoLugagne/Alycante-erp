import { useEffect, useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { useAppSettings } from '@/core/AppSettingsContext'
import { ModelFormPage, ModelFormSaveButton } from '@/core/ModelFormPage'
import { reloadApp } from '@/core/reloadApp'
import {
  ViewPatchApplier,
  ViewPatchProvider,
  useViewPatchContext,
  type ResolvedViewPatch,
} from '@/core/viewInheritance'
import type { AddonPageProps } from '@/core/types'

interface SidebarSection {
  sectionId: string
  label: string
  sequence: number
  group?: string
  groupLabel?: string
  addon: string
  pageId: string
}

interface SidebarSectionGroup {
  key: string
  label?: string
  sections: SidebarSection[]
}

const DEFAULT_SECTION_SEQUENCE = 100

function sidebarSectionsFromPatches(patches: ResolvedViewPatch[]): SidebarSection[] {
  return patches
    .filter((patch) => patch.sectionId && patch.label)
    .map((patch) => ({
      sectionId: patch.sectionId!,
      label: patch.label!,
      sequence: patch.sequence ?? DEFAULT_SECTION_SEQUENCE,
      group: patch.group,
      groupLabel: patch.groupLabel,
      addon: patch.addon,
      pageId: patch.pageId,
    }))
}

function groupSidebarSections(sections: SidebarSection[]): SidebarSectionGroup[] {
  const ungrouped: SidebarSection[] = []
  const grouped = new Map<string, SidebarSectionGroup>()

  for (const section of sections) {
    if (!section.group) {
      ungrouped.push(section)
      continue
    }

    const existing = grouped.get(section.group)
    if (existing) {
      existing.sections.push(section)
      continue
    }

    grouped.set(section.group, {
      key: section.group,
      label: section.groupLabel,
      sections: [section],
    })
  }

  const sortSections = (left: SidebarSection, right: SidebarSection) => {
    if (left.sequence !== right.sequence) {
      return left.sequence - right.sequence
    }
    return left.label.localeCompare(right.label)
  }

  ungrouped.sort(sortSections)
  const groups = [...grouped.values()]
  for (const group of groups) {
    group.sections.sort(sortSections)
  }
  groups.sort((left, right) => {
    const leftSeq = left.sections[0]?.sequence ?? DEFAULT_SECTION_SEQUENCE
    const rightSeq = right.sections[0]?.sequence ?? DEFAULT_SECTION_SEQUENCE
    return leftSeq - rightSeq
  })

  const result: SidebarSectionGroup[] = []
  if (ungrouped.length > 0) {
    result.push({ key: '__ungrouped__', sections: ungrouped })
  }
  result.push(...groups)
  return result
}

export const pageDefinition = {
  id: 'core.parameters',
  name: 'Parameters',
  description: 'Application and module settings',
  path: '/core/parameters/:id',
  type: 'form',
  model: 'core.parameters',
  fields: [
    'application_name',
    'default_language',
    'maintenance_mode',
    'dark_mode',
    'allow_registration',
  ],
  deferViewPatching: true,
} as const

export default function Parameters({ page }: AddonPageProps) {
  const { t } = useTranslation()
  const { applyParameters } = useAppSettings()
  const { patches, pageId } = useViewPatchContext()
  const [searchParams, setSearchParams] = useSearchParams()

  const sections = useMemo(
    () => sidebarSectionsFromPatches(patches),
    [patches],
  )

  const sectionGroups = useMemo(() => groupSidebarSections(sections), [sections])

  const defaultSectionId = useMemo(() => {
    const sorted = [...sections].sort((left, right) => {
      if (left.sequence !== right.sequence) {
        return left.sequence - right.sequence
      }
      return left.label.localeCompare(right.label)
    })
    return sorted[0]?.sectionId ?? null
  }, [sections])

  const activeSectionId = searchParams.get('section') ?? defaultSectionId
  const resolvedSectionId = activeSectionId ?? defaultSectionId

  useEffect(() => {
    if (sections.length === 0 || resolvedSectionId === null) {
      return
    }
    if (!sections.some((section) => section.sectionId === resolvedSectionId)) {
      setSearchParams({ section: defaultSectionId! }, { replace: true })
    }
  }, [defaultSectionId, resolvedSectionId, sections, setSearchParams])

  const selectSection = (sectionId: string) => {
    setSearchParams({ section: sectionId })
  }

  if (sections.length === 0) {
    return <p className="page-status">{t('status.noParameterSections')}</p>
  }

  return (
    <ModelFormPage page={page} stayOnPage afterSave={applyParameters}>
      <ViewPatchProvider
        pageId={pageId}
        patches={patches}
        activeSectionId={activeSectionId}
      >
        <ViewPatchApplier>
          <section className="parameters-page">
            <header className="parameters-page__header">
              <div>
                <h1>{page.name ?? t('parameters.title')}</h1>
                <p className="parameters-page__subtitle">
                  {t('parameters.subtitle')}
                </p>
              </div>
              <div className="action-bar action-bar--form" role="toolbar" aria-label={t('actions.formActions')}>
                <button
                  type="button"
                  className="action-bar__button action-bar__button--cancel"
                  onClick={() => reloadApp()}
                >
                  {t('actions.cancel')}
                </button>
                <ModelFormSaveButton />
              </div>
            </header>

            <div className="parameters-page__layout">
              <aside className="parameters-page__sidebar" aria-label={t('parameters.settingsSections')}>
                <nav className="parameters-nav">
                  {sectionGroups.map((group) => (
                    <div
                      key={group.key}
                      className={
                        group.key === '__ungrouped__'
                          ? 'parameters-nav__block'
                          : 'parameters-nav__block parameters-nav__block--grouped'
                      }
                    >
                      {group.label && (
                        <span className="parameters-nav__group-label">{group.label}</span>
                      )}
                      <ul className="parameters-nav__list">
                        {group.sections.map((section) => (
                          <li key={`${section.addon}:${section.sectionId}`}>
                            <button
                              type="button"
                              className={
                                resolvedSectionId === section.sectionId
                                  ? 'parameters-nav__item parameters-nav__item--active'
                                  : 'parameters-nav__item'
                              }
                              onClick={() => selectSection(section.sectionId)}
                            >
                              {section.label}
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </nav>
              </aside>

              <div className="parameters-page__content" />
            </div>
          </section>
        </ViewPatchApplier>
      </ViewPatchProvider>
    </ModelFormPage>
  )
}
