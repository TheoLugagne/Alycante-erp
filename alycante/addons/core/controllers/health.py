"""Core module HTTP controllers."""

from alycante.http.routing import route
from alycante.http.views import (
    BootstrapView,
    HealthView,
    MenuListView,
    PageListColumnsView,
    PageListView,
    StyleListView,
)


@route("health/", name="core.health", module="core")
class CoreHealthView(HealthView):
    pass


@route("bootstrap/", name="core.bootstrap", module="core")
class CoreBootstrapView(BootstrapView):
    pass


@route("menus/", name="core.menu.list", module="core")
class CoreMenuListView(MenuListView):
    pass


@route("pages/", name="core.page.list", module="core")
class CorePageListView(PageListView):
    pass


@route(
    "pages/<str:page_id>/columns/",
    name="core.page.columns",
    module="core",
    methods=("GET", "PUT"),
)
class CorePageColumnsView(PageListColumnsView):
    pass


@route("styles/", name="core.style.list", module="core")
class CoreStyleListView(StyleListView):
    pass
