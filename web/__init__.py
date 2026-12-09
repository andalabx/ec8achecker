"""Public surface of the web package. `make_app` builds the routes this commit serves."""

from .service import HEALTH_ROUTE, MAX_UPLOAD_BYTES, ROUTE, make_app, serve

__all__ = ["HEALTH_ROUTE", "MAX_UPLOAD_BYTES", "ROUTE", "make_app", "serve"]
