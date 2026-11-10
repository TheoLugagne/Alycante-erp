manifest = {
    "name": "Calendar",
    "version": "1.0.0",
    "depends": ["core"],
    "pages": [
        "views/EventList.tsx",
        "views/EventForm.tsx",
        "views/EventCalendar.tsx",
        "views/EventTypeList.tsx",
        "views/EventTypeForm.tsx",
        "views/SourceList.tsx",
        "views/SourceForm.tsx",
    ],
    "menus": "views/menus.yaml",
    "data": [
        "data/event_types.yaml",
        "data/permissions.yaml",
    ],
}
