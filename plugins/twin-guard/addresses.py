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

import ipaddress
import re
from types import MappingProxyType
from urllib.parse import urljoin, urlsplit, urlunsplit

ORIGINS = ("principal", "search", "link")
_IN_TEXT = re.compile(r"(?i)\bhttps?://[^\s<>\"'`()\[\]{}]+")
_MD_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)")
_HREF = re.compile(r"(?i)\bhref\s*=\s*[\"']([^\"']+)[\"']")
_TRAILING = ".,;:!?'\""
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
    if key is None or seen.get(key) in (origin, "principal"):
        return seen                   # the person's own word is never downgraded
    new = dict(seen)
    new[key] = origin
    return MappingProxyType(new)


def resolve_link(base_url, href):
    """Absolute address of a link found on the page at ``base_url``."""
    if canonical(base_url) is None or not isinstance(href, str):
        return None
    return canonical(urljoin(base_url, href.strip()))


def origin_of(seen, url):
    """Where a seen address came from ("principal", "search", "link"), or None."""
    key = canonical(url)
    return seen.get(key) if key is not None else None


def host_of(url):
    """The host of a canonical address (no port), or None."""
    key = canonical(url)
    return urlsplit(key).hostname if key is not None else None


_LOCAL_SUFFIXES = (".localhost", ".localdomain", ".local", ".internal", ".intranet",
                   ".lan", ".corp", ".home", ".test", ".invalid", ".arpa", ".ts.net")
_NUMERIC_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")


def is_public_host(host):
    """True if ``host`` names a place on the public internet (review M2).

    Refused: IP literals that are not globally routable (loopback, private,
    link-local, the 100.64.0.0/10 shared range Tailscale uses, multicast),
    numeric forms some fetchers read as IPv4 (``127.1``, ``2130706433``,
    ``0x7f.1``), single-label names and local-only suffixes. Not caught here:
    a public name whose DNS points at a private address, and an HTTP redirect
    the fetch tool follows to one."""
    if not isinstance(host, str) or not host:
        return False
    h = host.strip("[]").rstrip(".").lower()
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        ip = None
    if ip is not None:
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
            ip = ip.ipv4_mapped
        return ip.is_global and not ip.is_multicast
    if "." not in h or h == "localhost" or h.endswith(_LOCAL_SUFFIXES):
        return False
    return _NUMERIC_LABEL.fullmatch(h.rsplit(".", 1)[-1]) is None


def is_allowed(seen, url):
    """True if ``url`` may be fetched: its canonical form is in the seen set."""
    key = canonical(url)
    return key is not None and key in seen


def find_in_text(text):
    """Canonical http(s) addresses written in full in ``text`` (decision S1).

    Bare domains are not addresses here. Trailing sentence punctuation is
    dropped. Anything that fails ``canonical`` is left out.
    """
    if not isinstance(text, str):
        return []
    found = []
    for match in _IN_TEXT.finditer(text):
        key = canonical(match.group(0).rstrip(_TRAILING))
        if key is not None and key not in found:
            found.append(key)
    return found


def links_in_page(page_url, content):
    """Canonical addresses linked from a fetched page: full addresses in the
    text, Markdown link targets and HTML href values, resolved against
    ``page_url``."""
    if canonical(page_url) is None or not isinstance(content, str):
        return []
    found = list(find_in_text(content))
    for pattern in (_MD_LINK, _HREF):
        for match in pattern.finditer(content):
            key = resolve_link(page_url, match.group(1))
            if key is not None and key not in found:
                found.append(key)
    return found
