# Addon `demo` — Documentation Index

## Overview

The `demo` addon (`alycante/addons/demo/`) is a minimal, self-contained reference module (`depends: ["core"]`) designed to showcase Alycante's core extension patterns:
1. **Base Model Definition**: `demo.contact` (`models/Contact.py`).
2. **In-Place Model Extension (`_inherit`)**: `ContactExtension` (`models/ContactExtension.py`), adding fields (`phone`, `notes`, `bio_html`, `bio_md`) and an `_on_write` lifecycle hook to `demo.contact`.
3. **Delegation Inheritance (`_inherits`)**: `demo.employee` (`models/Employee.py`), delegating contact fields to `demo.contact` via `contact_id`.
4. **CRUD & XPath View Inheritance**: Base list/form/edit/create TSX views (`ContactList.tsx`, `ContactForm.tsx`, `ContactEditForm.tsx`, `ContactCreate.tsx`) plus an XPath view extension (`ContactListExtension.tsx`) that injects a translated banner before the contact table.
5. **Menus, Seed Data, Permissions & Per-Addon i18n**: `views/menus.yaml`, `data/contacts.yaml`, `data/permissions.yaml`, and `i18n/fr.po`.

## Topic Guides

| Guide | Summary | When to Read |
|-------|---------|--------------|
| [`./demo-addon.md`](./demo-addon.md) | Complete walkthrough of `demo.contact`, `ContactExtension` (`_inherit`), `demo.employee` (`_inherits`), TSX views (`ContactList.tsx`, `ContactListExtension.tsx`, `ContactForm.tsx`, `ContactEditForm.tsx`, `ContactCreate.tsx`), `menus.yaml`, `data/contacts.yaml`, `data/permissions.yaml`, and how to add `EmployeeList.tsx` / `EmployeeForm.tsx`. | Using `demo` as a template for a new addon, learning `_inherit` vs. `_inherits` by example, or testing XPath `viewPatches` and CRUD page definitions. |
