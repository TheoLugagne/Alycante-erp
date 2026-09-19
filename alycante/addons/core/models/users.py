from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.contrib.auth.hashers import identify_hasher

from alycante.models import Model
from alycante.fields import fields
from alycante.tools.password import verify_password

if TYPE_CHECKING:
    from alycante.orm.models import Recordset


class CoreUsers(Model):
    _name = "core.users"
    _description = "Users"

    name = fields.Char(string="Name")
    email = fields.Char(string="Email", required=True, index=True, unique=True)
    password = fields.Char(string="Password", password=True)
    is_active = fields.Boolean(string="Is Active")
    is_superuser = fields.Boolean(string="Is Superuser", readonly=True)
    groups = fields.Many2Many(string="Groups", model="core.groups")

    def _get_stored_password(self) -> str | None:
        self.ensure_one()
        table = self._model._table
        assert table is not None
        with self.env.cr.cursor() as cursor:
            cursor.execute(
                f'SELECT "password" FROM "{table}" WHERE id = %s',
                (self.id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        value = row.get("password")
        return str(value) if value is not None else None

    def check_password(self, plain: str) -> bool:
        stored = self._get_stored_password()
        if not stored:
            return False
        return verify_password(plain, stored)

    def _upgrade_legacy_password(self, plain: str, stored: str) -> None:
        try:
            identify_hasher(stored)
        except ValueError:
            self.write({"password": plain})

    @classmethod
    def authenticate(
        cls,
        env: Any,
        email: str,
        password: str,
    ) -> Recordset:
        users = env.sudo()[cls._name].search([("email", "=", email)], limit=1)
        if not users:
            return users
        user = users.ensure_one()
        rows = user.read(["is_active"])
        if not rows or rows[0].get("is_active") is not True:
            return env.sudo()[cls._name]
        stored = user._get_stored_password()
        if not stored or not verify_password(password, stored):
            return env.sudo()[cls._name]
        user._upgrade_legacy_password(password, stored)
        return user

    def is_admin(self) -> bool:
        self.ensure_one()
        return self.is_superuser
