"""Output filter for the final reply (TWIN-SR-SEC-03; TWIN-TDD-001 2.7).

Runs in ``transform_llm_output``. In one pass over the sanitized reply:
- images (Markdown or ``<img>``) are never kept: alt text plus the address,
  defanged;
- links (Markdown, ``<a href>``, ``<autolinks>``, bare ``http(s)://`` or
  ``www.`` text) stay, shown in full, only when the host is in
  ``output_hosts``; otherwise the address is defanged (decision O1, B);
- non-ASCII host names are shown in punycode;
- other HTML tags are removed.
Defanged means ``hxxps://evil[.]example/path``: readable, but not a link, so
it can't be clicked and chat apps don't fetch a preview.
"""

import re
from urllib.parse import urlsplit

from . import sanitizer

_ADDR = r"<?([^\s<>()]+(?:\([^\s<>()]*\)[^\s<>()]*)*)>?"
_TITLE = r'(?:\s+"[^"]*")?'
_PATTERN = re.compile(
    r"(?P<mdimg>!\[(?P<mdimg_alt>[^\]]*)\]\(\s*" + _ADDR.replace("(", "(?P<mdimg_url>", 1) + _TITLE + r"\s*\))"
    r"|(?P<mdlink>\[(?P<mdlink_text>[^\]]*)\]\(\s*" + _ADDR.replace("(", "(?P<mdlink_url>", 1) + _TITLE + r"\s*\))"
    r"|(?P<img><img\b[^>]*>)"
    r"|(?P<a><a\b(?P<a_attrs>[^>]*)>(?P<a_text>.*?)</a\s*>)"
    r"|(?P<auto><(?P<auto_url>(?:https?://|www\.)[^\s<>]+)>)"
    r"|(?P<bare>\b(?:https?://|www\.)[^\s<>\"'`]+)"
    r"|(?P<tag></?[A-Za-z!][^>]*>)",
    re.IGNORECASE | re.DOTALL,
)
_ATTR = re.compile(r"""(?i)\b(src|href|alt)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
_TRAILING = ".,;:!?'\""


def _host_ascii(host):
    try:
        return host.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None


def _parts(url):
    """(scheme, ascii host, rest of the address after the host), or None."""
    if url.lower().startswith("www."):
        url = "http://" + url
    try:
        p = urlsplit(url)
        p.port
    except ValueError:
        return None
    if p.scheme.lower() not in ("http", "https") or not p.hostname:
        return None
    host = _host_ascii(p.hostname)
    if not host:
        return None
    netloc = p.netloc
    at = netloc.rfind("@")
    userinfo = netloc[:at + 1] if at >= 0 else ""
    port = netloc[netloc.rfind(":"):] if p.port is not None else ""
    rest = url.split(p.netloc, 1)[1] if p.netloc else ""
    return p.scheme.lower(), host, userinfo, port, rest


def shown(url):
    """The address with its host in punycode, or None if it isn't http(s)."""
    parts = _parts(url)
    if parts is None:
        return None
    scheme, host, userinfo, port, rest = parts
    return f"{scheme}://{userinfo}{host}{port}{rest}"


def defang(url):
    parts = _parts(url)
    if parts is None:
        return "[address removed]"
    scheme, host, userinfo, port, rest = parts
    return (f"{scheme.replace('tt', 'xx')}://{userinfo.replace('@', '[@]')}"
            f"{host.replace('.', '[.]')}{port}{rest}")


def is_allowed(url, hosts):
    parts = _parts(url)
    if parts is None:
        return False
    scheme, host, userinfo, port, _ = parts
    return not userinfo and not port and host in hosts


def _link(text, url, hosts):
    address = shown(url) if is_allowed(url, hosts) else defang(url)
    text = text.strip()
    return f"{text} ({address})" if text and text != url else address


def _attrs(raw):
    return {m.group(1).lower(): next(g for g in m.groups()[1:] if g is not None)
            for m in _ATTR.finditer(raw)}


def _bare(url, hosts):
    tail = ""
    while url and url[-1] in _TRAILING + ")":
        if url[-1] == ")" and url.count("(") >= url.count(")"):
            break
        tail = url[-1] + tail
        url = url[:-1]
    return _link("", url, hosts) + tail


def filter_output(text, hosts):
    """Return the reply as the principal may see it (SEC-03)."""
    hosts = frozenset(hosts)
    text = sanitizer.sanitize(text if isinstance(text, str) else "")

    def one(m):
        if m.group("mdimg"):
            return _image(m.group("mdimg_alt"), m.group("mdimg_url"))
        if m.group("mdlink"):
            return _link(_inner(m.group("mdlink_text")), m.group("mdlink_url"), hosts)
        if m.group("img"):
            a = _attrs(m.group("img"))
            return _image(a.get("alt", ""), a.get("src", ""))
        if m.group("a"):
            href = _attrs(m.group("a_attrs")).get("href", "")
            return _link(_inner(m.group("a_text")), href, hosts)
        if m.group("auto"):
            return _link("", m.group("auto_url"), hosts)
        if m.group("bare"):
            return _bare(m.group("bare"), hosts)
        return ""                          # any other HTML tag

    def _inner(s):
        return _PATTERN.sub(one, s)

    return _PATTERN.sub(one, text)


def _image(alt, url):
    alt = re.sub(r"\s+", " ", alt or "").strip()
    return f"[image{': ' + alt if alt else ''}, not shown: {defang(url) if url else 'no address'}]"
