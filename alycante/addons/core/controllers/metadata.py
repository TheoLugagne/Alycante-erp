"""Model metadata HTTP endpoints."""

from alycante.http.routing import route
from alycante.http.views import (
    ModelFieldsView,
    ModelNameGetView,
    ModelOnchangeView,
    ModelReadView,
)


@route(
    "models/<path:model_name>/fields/",
    name="core.models.fields",
    module="core",
)
class CoreModelFieldsView(ModelFieldsView):
    pass


@route(
    "models/<path:model_name>/name_get/",
    name="core.models.name_get",
    module="core",
    methods=("POST",),
)
class CoreModelNameGetView(ModelNameGetView):
    pass


@route(
    "models/<path:model_name>/onchange/",
    name="core.models.onchange",
    module="core",
    methods=("POST",),
)
class CoreModelOnchangeView(ModelOnchangeView):
    pass


@route(
    "models/<path:model_name>/read/",
    name="core.models.read",
    module="core",
    methods=("POST",),
)
class CoreModelReadView(ModelReadView):
    pass
