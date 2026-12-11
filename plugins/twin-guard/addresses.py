"""Seen-address rule: fetch only addresses already seen (TWIN-SR-IF-05).

An address joins the seen set when the principal sends it, a search returns
it, or a fetched page links to it. Anything else is refused, including an
address the model builds or changes (a new query string, another host).

Comparison is on a canonical form (RFC 3986, 6.2.2 and 6.2.3): lower-case
scheme and host, host in IDNA ASCII form, default port dropped, empty path as
"/", percent-encoding hex in upper case, fragment dropped (it is never sent).
Path and query are otherwise compared exactly. Addresses with user info, a
scheme other than http or https, or no host are refused outright.

Note: Python's built-in "idna" codec implements IDNA 2003 (RFC 3490), not
IDNA 2008 (RFC 5891). Which one to follow is an open decision.
All functions are pure; the seen set is an immutable mapping value.
"""

import re
from types import MappingProxyType
from urllib.parse import urljoin, urlsplit, urlunsplit

ORIGINS = ("principal", "search", "link")
_DEFAULT_PORTS = {"http": 80, "https": 443}
_PCT = re.compile(r"%[0-9a-fA-F]{2}")


def canonical(url):
    """Return the canonical form of ``url``, or None if it is not fetchable."""
    if not isinstance(url, str) or not url or url != url.strip():
        return None
    if any(ord(c) < 0x21 or ord(c) == 0x7F for c in url):
        return None
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    scheme = parts.scheme.lower()
    if scheme not in _DEFAULT_PORTS:
        return None
    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        return None
    host = parts.hostname
    if not host:
        return None
    try:
        host = host.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None
    if not host:
        return None
    netloc = host if port in (None, _DEFAULT_PORTS[scheme]) else f"{host}:{port}"
    path = _PCT.sub(lambda m: m.group(0).upper(), parts.path) or "/"
    query = _PCT.sub(lambda m: m.group(0).upper(), parts.query)
    return urlunsplit((scheme, netloc, path, query, ""))


def empty():
    return MappingProxyType({})


def add(seen, url, origin):
    """Return a new seen set with ``url`` added (unchanged if not fetchable)."""
    if origin not in ORIGINS:
        raise ValueError(f"unknown origin: {origin!r}")
    key = canonical(url)
    if key is None or key in seen:
        return seen
    new = dict(seen)
    new[key] = origin
    return MappingProxyType(new)


def resolve_link(base_url, href):
    """Absolute address of a link found on the page at ``base_url``."""
    if canonical(base_url) is None or not isinstance(href, str):
        return None
    return canonical(urljoin(base_url, href.strip()))


def is_allowed(seen, url):
    """True if ``url`` may be fetched: its canonical form is in the seen set."""
    key = canonical(url)
    return key is not None and key in seen
