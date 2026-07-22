manifest = {
    "name": "Project",
    "version": "1.0.0",
    "depends": ["core"],
    "pages": [
        "views/ProjectList.tsx",
        "views/ProjectForm.tsx",
        "views/ProjectCreate.tsx",
        "views/TaskList.tsx",
        "views/TaskForm.tsx",
        "views/TaskCreate.tsx",
        "views/StatusList.tsx",
        "views/StatusForm.tsx",
        "views/StatusCreate.tsx",
        "views/TagList.tsx",
        "views/MilestoneList.tsx",
    ],
    "menus": "views/menus.yaml",
    "data": [
        "data/status.yaml",
        "data/tags.yaml",
    ],
}
