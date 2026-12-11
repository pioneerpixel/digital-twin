"""Sanitizer: strip invisible characters, then NFKC (TWIN-SR-SEC-01).

Ported from the tested code in the twin prompt draft v0.8, appendix
("sanitizer, tested Dec 11"). Behavior is unchanged; the three special
characters are written as escapes so they can be seen in review.

Rules, in order:
- drop tag characters U+E0000..E007F and variation selectors U+FE00..FE0D
  and U+E0100..E01EF;
- keep one VS15 (U+FE0E) or VS16 (U+FE0F) only straight after a visible
  character;
- keep ZWJ (U+200D) only between two emoji (or after VS16, before an emoji);
- drop every other format (Cf) character;
- NFKC-normalize the result.

Accepted losses (builder notes): subdivision flags, ZWJ and ZWNJ in Indic
and Persian text, and bidi controls.

Not here yet: "convert to visible text" (HTML to text) runs before this.
"""

import unicodedata as u

ZWJ, VS15, VS16 = "‍", "︎", "️"


def emojiish(ch):
    return u.category(ch) in ("So", "Sk")


def strip_invisible(text):
    out = []
    chars = list(text)
    for i, ch in enumerate(chars):
        cp = ord(ch)
        if (0xE0000 <= cp <= 0xE007F or 0xE0100 <= cp <= 0xE01EF
                or 0xFE00 <= cp <= 0xFE0D):
            continue                      # tags, variation selectors
        if ch in (VS15, VS16):            # one, straight after a visible char
            if (out and not out[-1].isspace()
                    and out[-1] not in (VS15, VS16, ZWJ)
                    and u.category(out[-1]) not in ("Cf", "Mn")):
                out.append(ch)
            continue
        if ch == ZWJ:                     # only inside an emoji sequence
            nxt = chars[i + 1] if i + 1 < len(chars) else ""
            prev = out[-1] if out else ""
            if prev and nxt and (emojiish(prev) or prev == VS16) and emojiish(nxt):
                out.append(ch)
            continue
        if u.category(ch) == "Cf":
            continue                      # other format characters
        out.append(ch)
    return u.normalize("NFKC", "".join(out))


sanitize = strip_invisible
