"""Module installation HTTP endpoints."""

from alycante.http.routing import route
from alycante.http.views import (
    ModuleInstallView,
    ModuleListView,
    ModuleUninstallView,
    ModuleUpgradeView,
)


@route("modules/", name="core.modules.api.list", module="core")
class CoreModuleListView(ModuleListView):
    pass


@route(
    "modules/<slug:slug>/install/",
    name="core.modules.api.install",
    module="core",
    methods=("POST",),
)
class CoreModuleInstallView(ModuleInstallView):
    pass


@route(
    "modules/<slug:slug>/uninstall/",
    name="core.modules.api.uninstall",
    module="core",
    methods=("POST",),
)
class CoreModuleUninstallView(ModuleUninstallView):
    pass


@route(
    "modules/<slug:slug>/upgrade/",
    name="core.modules.api.upgrade",
    module="core",
    methods=("POST",),
)
class CoreModuleUpgradeView(ModuleUpgradeView):
    pass
