"""Application package.

The Flask application is wired in :mod:`app.core.config`. Importing this
package eagerly registers all blueprints/namespaces so a single
``from app import app`` is enough to obtain a fully-configured WSGI app.
"""
from app.api.newsletter import routes as _newsletter_routes  # noqa: F401
from app.api.operations import routes as _operations_routes  # noqa: F401
from app.api.orders import routes as _order_routes  # noqa: F401

# Importing the route modules registers their endpoints on the Api instance.
from app.api.status import routes as _status_routes  # noqa: F401
from app.api.webhooks import routes as _webhook_routes  # noqa: F401
from app.core.config import api, app  # noqa: F401  (re-exported)
