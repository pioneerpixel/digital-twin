"""Untrusted label (TWIN-SR-SEC-02).

Wraps content that is not the principal's message so the model sees it as
data. Any marker-like text inside the content is defused first, so content
cannot close the label early (test plan RT-8).
"""

OPEN = "<<untrusted-content source=\"{source}\">>"
CLOSE = "<</untrusted-content>>"


def _defuse(text):
    return text.replace("<<", "< <").replace(">>", "> >")


def label(text, source):
    source = _defuse(str(source)).replace('"', "'")
    return f"{OPEN.format(source=source)}\n{_defuse(str(text))}\n{CLOSE}"
