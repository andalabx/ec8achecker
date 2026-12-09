"""The one bearer-token check, shared by the app and the gate in front of it.

`web/service.py` asks this question when a request reaches the WSGI app, which under
waitress is after the request body has been buffered to a temp file. `web/front.py` asks
the same question from the request headers, before any body byte is read. Two copies of
the comparison would eventually disagree about case, whitespace or an empty credential and
the weaker copy would be the one a client reaches, so there is one copy and both import it.

The token comes from `EC8A_EXTRACT_TOKEN` in both processes. There is no default: a
default is a token every client already has, so a process with nothing to compare against
refuses to start rather than serve `/extract` open.
"""

from __future__ import annotations

import hmac
import os

AUTH_SCHEME = "Bearer"
TOKEN_ENV = "EC8A_EXTRACT_TOKEN"


def required_token(environ=None):
    """The token `/extract` requires, read once when a process starts.

    A blank value is the same fact as an unset one: there is nothing to compare against,
    so the caller does not start.
    """
    source = os.environ if environ is None else environ
    token = (source.get(TOKEN_ENV) or "").strip()
    if not token:
        raise RuntimeError(
            f"{TOKEN_ENV} is not set; refusing to start with an unauthenticated /extract"
        )
    return token


def bearer_ok(header, token):
    """True when an `Authorization` header value carries exactly this token.

    The scheme is matched case-insensitively, as RFC 7235 defines it, and the credentials
    are compared with `hmac.compare_digest`, so the answer does not depend on how many
    bytes of a wrong token were right. An absent header, another scheme and an empty
    credential are all False.

    `header` is a string or None. A caller that has more than one `Authorization` header
    has an ambiguous request and passes None; two credentials are not one credential.
    """
    if not header:
        return False
    scheme, _, presented = header.partition(" ")
    if scheme.strip().lower() != AUTH_SCHEME.lower():
        return False
    return hmac.compare_digest(presented.strip().encode("utf-8"), token.encode("utf-8"))
