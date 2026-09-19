manifest = {
    "name": "Demo",
    "version": "1.1.0",
    "depends": ["core"],
    "pages": [
        "views/ContactList.tsx",
        "views/ContactListExtension.tsx",
        "views/ContactForm.tsx",
        "views/ContactEditForm.tsx",
        "views/ContactCreate.tsx",
    ],
    "menus": "views/menus.yaml",
    "data": [
        "data/contacts.yaml",
        "data/permissions.yaml",
    ],
}
