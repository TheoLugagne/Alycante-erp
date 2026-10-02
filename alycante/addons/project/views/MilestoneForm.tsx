import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'project.milestone.form',
    name: 'Milestone',
    type: 'form',
    model: 'project.milestone',
    path: '/project/milestones/:id',
    fields: [
        {name: 'name', pos: 'full'},
        {name: 'project_id', pos: 'full'},
        {name: 'status_id', pos: 'full', domain: [['target_slug', '=', 'project.milestone']]},
        {name: 'due_date', pos: 'full'},
    ],
} as const

export default function MilestoneForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}