"""Core module HTTP controllers."""

from alycante.http.routing import route
from alycante.http.views import HealthView, MenuListView, PageListView, StyleListView


@route("health/", name="core.health", module="core")
class CoreHealthView(HealthView):
    pass


@route("menus/", name="core.menu.list", module="core")
class CoreMenuListView(MenuListView):
    pass


@route("pages/", name="core.page.list", module="core")
class CorePageListView(PageListView):
    pass


@route("styles/", name="core.style.list", module="core")
class CoreStyleListView(StyleListView):
    pass
