manifest = {
    "name": "Project",
    "version": "1.3.0",
    "depends": ["core"],
    "pages": [
        "views/ProjectList.tsx",
        "views/ProjectForm.tsx",
        "views/TaskList.tsx",
        "views/TaskForm.tsx",
        "views/StatusList.tsx",
        "views/StatusForm.tsx",
        "views/StatusCreate.tsx",
        "views/TagList.tsx",
        "views/TagForm.tsx",
        "views/MilestoneList.tsx",
        "views/MilestoneForm.tsx",
    ],
    "menus": "views/menus.yaml",
    "data": [
        "data/status.yaml",
        "data/tags.yaml",
        "data/permissions.yaml",
    ],
}
