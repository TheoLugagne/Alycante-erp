import { ModelFormPage } from '@/core/ModelFormPage'
import type { AddonPageProps } from '@/core/types'

export const pageDefinition = {
    id: 'project.milestone.form',
    name: 'Milestone',
    type: 'form',
    model: 'project.milestone',
    path: '/project/milestones/:id',
    fields: [
        'name',
        'project_id',
        'status_id',
        'due_date',
    ],
} as const

export default function MilestoneForm({ page }: AddonPageProps) {
    return <ModelFormPage page={page} />
}