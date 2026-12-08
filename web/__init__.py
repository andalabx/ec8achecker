"""Public surface of the web package. `make_app` builds the one route this commit adds."""

from .service import MAX_UPLOAD_BYTES, ROUTE, make_app, serve

__all__ = ["MAX_UPLOAD_BYTES", "ROUTE", "make_app", "serve"]
