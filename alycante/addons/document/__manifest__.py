manifest = {
    "name": "Document",
    "version": "2.1.0",
    "depends": ["core"],
    "pages": [
        "views/DocumentList.tsx",
        "views/DocumentCreate.tsx",
        "views/DocumentForm.tsx",
        "views/SlashCommandList.tsx",
        "views/SlashCommandForm.tsx",
    ],
    "menus": "views/menus.yaml",
    "styles": ["styles/document.css"],
    "data": [
        "data/slash_commands.yaml",
        "data/permissions.yaml",
    ],
}