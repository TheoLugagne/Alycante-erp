"""Tests for model extension inheritance (MetaModel + ModelRegistry)."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.exceptions import AlycanteError
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset
from alycante.orm.tables import TableManager


def test_extension_infers_name_from_inherit() -> None:
    class ContactExtension(Model):
        _inherit = "test.contact"

        phone = fields.Char()

    assert ContactExtension._name == "test.contact"


def test_extension_registers_as_pending_and_merges_on_resolve() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _sequence = 10

        phone = fields.Char()

    assert "test.contact" in reg
    assert "phone" not in Contact._fields

    reg.resolve_inheritance()

    assert "phone" in Contact._fields
    assert Contact._extension_classes == (ContactExtension,)


def test_unknown_extension_target_raises_on_resolve() -> None:
    reg = ModelRegistry()

    class OrphanExtension(Model):
        _inherit = "missing.model"
        _registry = reg

        extra = fields.Char()

    with pytest.raises(AlycanteError, match="unknown extension target"):
        reg.resolve_inheritance()


def test_extension_field_override_replaces_descriptor() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        email = fields.Char()

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg

        email = fields.Text()

    reg.resolve_inheritance()

    assert Contact._fields["email"]._type == "text"


def test_on_write_hooks_chain_in_order() -> None:
    reg = ModelRegistry()
    calls: list[str] = []

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

        @classmethod
        def _on_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
            calls.append("base")

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _sequence = 10

        phone = fields.Char()

        @classmethod
        def _on_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
            calls.append("extension")

    reg.resolve_inheritance()

    recordset = Recordset(None, Contact)
    Contact._on_write(recordset, {"name": "Alice"})

    assert calls == ["base", "extension"]


def test_check_write_hooks_chain_in_order() -> None:
    reg = ModelRegistry()
    calls: list[str] = []

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

        @classmethod
        def _check_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
            calls.append("base")

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _sequence = 10

        phone = fields.Char()

        @classmethod
        def _check_write(cls, recordset: Recordset, vals: dict[str, Any]) -> None:
            calls.append("extension")

    reg.resolve_inheritance()

    recordset = Recordset(None, Contact)
    Contact._check_write(recordset, {"name": "Alice"})

    assert calls == ["base", "extension"]


def test_sync_registry_adds_nullable_column_for_extension_field() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _sequence = 10

        phone = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, str]]:
            return [
                {"column_name": "name"},
                {"column_name": "create_uid"},
                {"column_name": "create_date"},
                {"column_name": "write_uid"},
                {"column_name": "write_date"},
            ]

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()

    manager = TableManager()
    manager.sync_model_schema(Contact, mock_cr)

    alter_queries = [query for query, _ in executed if "ADD COLUMN" in query]
    assert len(alter_queries) == 1
    assert '"phone"' in alter_queries[0]
    assert "NULL" in alter_queries[0]


def test_unregister_prefix_restores_many2many_fields_on_base_model() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        name = fields.Char()
        tag_ids = fields.Many2Many("test.tag")

    class ArticleExtension(Model):
        _inherit = "test.article"
        _registry = reg
        _addon = "ext"
        _sequence = 10

        summary = fields.Char()

    reg.resolve_inheritance()
    assert "summary" in Article._fields

    reg.unregister_prefix("ext")

    assert "summary" not in Article._fields
    assert Article._fields["tag_ids"].name == "tag_ids"


def test_unregister_prefix_restores_base_model_without_removed_extension() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _addon = "ext"
        _sequence = 10

        phone = fields.Char()

    reg.resolve_inheritance()
    assert "phone" in Contact._fields

    reg.unregister_prefix("ext")
    assert "phone" not in Contact._fields
    assert Contact._extension_classes == ()


def test_unregister_prefix_keeps_remaining_extensions_on_shared_base() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class FirstExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _addon = "first"
        _sequence = 10

        phone = fields.Char()

    class SecondExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _addon = "second"
        _sequence = 20

        notes = fields.Text()

    reg.resolve_inheritance()
    assert "phone" in Contact._fields
    assert "notes" in Contact._fields

    reg.unregister_prefix("first")
    assert "phone" not in Contact._fields
    assert "notes" in Contact._fields
    assert Contact._extension_classes == (SecondExtension,)


def test_resolve_is_idempotent_after_reload_style_requeue() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg
        _addon = "ext"
        _sequence = 10

        phone = fields.Char()

    reg.resolve_inheritance()
    assert "phone" in Contact._fields

    reg.unregister_prefix("ext")
    reg.register_extension(ContactExtension)
    reg.resolve_inheritance()

    assert "phone" in Contact._fields
    assert len(Contact._extension_classes) == 1


def test_demo_contact_extension_loads_via_addon() -> None:
    from alycante.modules.registry import load_addon

    reg = ModelRegistry()
    load_addon("demo", registry=reg, load_http=False)

    Contact = reg.get("demo.contact")
    assert "phone" in Contact._fields
    assert "notes" in Contact._fields
    assert len(Contact._extension_classes) == 1
    assert Contact._extension_classes[0].__name__ == "ContactExtension"


def test_classical_child_has_parent_fields_and_own_fields() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)
        email = fields.Char()

    class BusinessContact(Model):
        _name = "test.business_contact"
        _inherit = "test.contact"
        _registry = reg

        company = fields.Char()

    assert "name" not in BusinessContact._fields
    assert BusinessContact._table == "test_business_contact"

    reg.resolve_inheritance()

    assert "name" in BusinessContact._fields
    assert "email" in BusinessContact._fields
    assert "company" in BusinessContact._fields
    assert BusinessContact._inherit_parents == (Contact,)


def test_classical_child_field_override_replaces_parent_descriptor() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        email = fields.Char()

    class BusinessContact(Model):
        _name = "test.business_contact"
        _inherit = "test.contact"
        _registry = reg

        email = fields.Text()

    reg.resolve_inheritance()

    assert BusinessContact._fields["email"]._type == "text"


def test_classical_child_create_persists_to_child_table_only() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)

    class BusinessContact(Model):
        _name = "test.business_contact"
        _inherit = "test.contact"
        _registry = reg

        company = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, int]:
            return {"id": 42}

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1

    recordset = Recordset(env, BusinessContact)
    created = recordset.create({"name": "Alice", "company": "Acme"})

    assert created.ids == (42,)
    assert len(executed) == 1
    query, params = executed[0]
    assert '"test_business_contact"' in query
    assert '"test_contact"' not in query
    assert '"name"' in query
    assert '"company"' in query
    assert params is not None
    assert "Alice" in params
    assert "Acme" in params


def test_classical_child_overrides_parent_method() -> None:
    reg = ModelRegistry()
    calls: list[str] = []

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

        @classmethod
        def display_name(cls, recordset: Recordset) -> str:
            calls.append("parent")
            return "parent"

    class BusinessContact(Model):
        _name = "test.business_contact"
        _inherit = "test.contact"
        _registry = reg

        company = fields.Char()

        @classmethod
        def display_name(cls, recordset: Recordset) -> str:
            calls.append("child")
            return "child"

    reg.resolve_inheritance()

    recordset = Recordset(None, BusinessContact)
    assert BusinessContact.display_name(recordset) == "child"
    assert calls == ["child"]


def test_classical_child_inherits_parent_method_when_not_overridden() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

        @classmethod
        def display_name(cls, recordset: Recordset) -> str:
            return "from-parent"

    class BusinessContact(Model):
        _name = "test.business_contact"
        _inherit = "test.contact"
        _registry = reg

        company = fields.Char()

    reg.resolve_inheritance()

    recordset = Recordset(None, BusinessContact)
    assert BusinessContact.display_name(recordset) == "from-parent"


def test_classical_inherits_merged_extension_fields_from_parent() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class ContactExtension(Model):
        _inherit = "test.contact"
        _registry = reg

        phone = fields.Char()

    class BusinessContact(Model):
        _name = "test.business_contact"
        _inherit = "test.contact"
        _registry = reg

        company = fields.Char()

    reg.resolve_inheritance()

    assert "phone" in BusinessContact._fields
    assert "company" in BusinessContact._fields


def test_unknown_classical_parent_raises_on_resolve() -> None:
    reg = ModelRegistry()

    class BusinessContact(Model):
        _name = "test.business_contact"
        _inherit = "missing.model"
        _registry = reg

        company = fields.Char()

    with pytest.raises(AlycanteError, match="unknown classical parent"):
        reg.resolve_inheritance()


# --- Delegation inheritance (_inherits) ---


def test_delegation_merges_parent_fields_as_proxies() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)
        email = fields.Char()

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("test.contact", required=True, ondelete="cascade")
        department = fields.Char()

    reg.resolve_inheritance()

    assert "name" in Employee._fields
    assert "email" in Employee._fields
    assert Employee._fields["name"].inherited is True
    assert Employee._fields["name"].inherited_from == "test.contact"
    assert Employee._fields["name"].delegate_via == "contact_id"
    assert Employee._fields["department"].inherited is False


def test_delegation_invalid_fk_raises_on_resolve() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("other.model", required=True)
        department = fields.Char()

    with pytest.raises(AlycanteError, match="must point to"):
        reg.resolve_inheritance()


def test_delegation_create_auto_creates_parent() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("test.contact", required=True, ondelete="cascade")
        department = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []
    next_id = {"value": 1}

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, int]:
            current = next_id["value"]
            next_id["value"] += 1
            return {"id": current}

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg

    recordset = Recordset(env, Employee)
    created = recordset.create({"name": "Alice", "department": "Sales"})

    assert created.ids == (2,)
    assert len(executed) == 2
    parent_query, parent_params = executed[0]
    child_query, child_params = executed[1]
    assert '"test_contact"' in parent_query
    assert '"name"' in parent_query
    assert parent_params is not None
    assert "Alice" in parent_params
    assert '"test_employee"' in child_query
    assert '"contact_id"' in child_query
    assert '"department"' in child_query
    assert child_params is not None
    assert 1 in child_params
    assert "Sales" in child_params


def test_delegation_read_fetches_parent_fields() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("test.contact", required=True, ondelete="cascade")
        department = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            query, _ = executed[-1]
            if '"test_employee"' in query:
                return [{"id": 10, "contact_id": 5, "department": "Sales"}]
            if '"test_contact"' in query:
                return [{"id": 5, "name": "Alice"}]
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg

    recordset = Recordset(env, Employee, (10,))
    rows = recordset.read(["name", "department"])

    assert rows == [{"id": 10, "name": "Alice", "department": "Sales"}]


def test_delegation_write_routes_delegated_fields_to_parent() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("test.contact", required=True, ondelete="cascade")
        department = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            query, _ = executed[-1]
            if "SELECT" in query and '"test_employee"' in query:
                return [{"id": 10, "contact_id": 5}]
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg

    recordset = Recordset(env, Employee, (10,))
    recordset.write({"name": "Bob", "department": "HR"})

    update_queries = [
        (query, params)
        for query, params in executed
        if query.strip().startswith("UPDATE")
    ]
    assert len(update_queries) == 2
    parent_update, parent_params = update_queries[0]
    child_update, child_params = update_queries[1]
    assert '"test_contact"' in parent_update
    assert '"name"' in parent_update
    assert parent_params is not None
    assert "Bob" in parent_params
    assert '"test_employee"' in child_update
    assert '"department"' in child_update
    assert child_params is not None
    assert "HR" in child_params


def test_delegation_unlink_cascades_to_parent_when_configured() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("test.contact", required=True, ondelete="cascade")
        department = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            query, _ = executed[-1]
            if "SELECT" in query and '"test_employee"' in query:
                return [{"id": 10, "contact_id": 5}]
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg

    recordset = Recordset(env, Employee, (10,))
    recordset.unlink()

    delete_queries = [query for query, _ in executed if query.strip().startswith("DELETE")]
    assert len(delete_queries) == 2
    assert '"test_employee"' in delete_queries[0]
    assert '"test_contact"' in delete_queries[1]


def test_delegation_search_joins_parent_for_delegated_domain() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char(required=True)

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("test.contact", required=True, ondelete="cascade")
        department = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, int]]:
            return [{"id": 10}]

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg

    recordset = Recordset(env, Employee)
    found = recordset.search([("name", "=", "Alice")])

    assert found.ids == (10,)
    assert len(executed) == 1
    query, params = executed[0]
    assert "JOIN" in query
    assert '"test_contact"' in query
    assert '"test_employee"' in query
    assert '__del_test_contact' in query
    assert params == ["Alice"]


def test_sync_registry_skips_inherited_columns_on_child_table() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    class Employee(Model):
        _name = "test.employee"
        _inherits = {"test.contact": "contact_id"}
        _registry = reg

        contact_id = fields.Many2One("test.contact", required=True, ondelete="cascade")
        department = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, str]]:
            return [
                {"column_name": "contact_id"},
                {"column_name": "department"},
                {"column_name": "create_uid"},
                {"column_name": "create_date"},
                {"column_name": "write_uid"},
                {"column_name": "write_date"},
            ]

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()

    manager = TableManager()
    manager.sync_model_schema(Employee, mock_cr)

    alter_queries = [query for query, _ in executed if "ADD COLUMN" in query]
    assert alter_queries == []


def test_demo_employee_loads_via_addon() -> None:
    from alycante.modules.registry import load_addon

    reg = ModelRegistry()
    load_addon("demo", registry=reg, load_http=False)

    Employee = reg.get("demo.employee")
    assert "name" in Employee._fields
    assert Employee._fields["name"].inherited is True
    assert "department" in Employee._fields

