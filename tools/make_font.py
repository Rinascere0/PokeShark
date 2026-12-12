"""Make the display font of the default theme, ``pokeshark/themes/sanguosha/art/display.ttf``: a part of an
open-licensed font, under a name of its own, holding what the page writes in it -- the names of the cards, the
names of the heroes and the words of the keys (``presenter.display_words``), with the letters, figures and signs
of ASCII.

    python tools/make_font.py --from <the font file>     # writes it
    python tools/make_font.py --check                    # says whether what is there has every letter

The font given has to be one whose licence lets it be changed and given on: the SIL Open Font License
(``NOTICE.md`` says which one was taken and from where).  A part of a font is a modified version of it: it is
renamed ``FAMILY`` here, so that it is never taken for the font it came from, and the notices inside the file --
its copyright and its licence -- are left as they are.  A letter that is not in it is drawn in the page's own
font (Qt and a browser fall back to it by themselves), so nothing is lost when a theme adds a word; ``--check``
says when the font has to be made again.

Needs fontTools (``python -m pip install fonttools``); nothing else in this repository does.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pokeshark import presenter  # noqa: E402

OUT = ROOT / "pokeshark" / "themes" / "sanguosha" / "art" / "display.ttf"
FAMILY = "PokeShark Display"
"""The name the part of the font is given: what Qt asks for it by (``ui/theme.py``)."""
STYLE = "Bold"
"""The one style the part of the font has: the page writes its large words bold."""


def letters(theme: presenter.Theme) -> str:
    """Every letter the page may write in the font of ``theme``, once each."""
    words = list(presenter.display_words(theme))
    return "".join(chr(code) for code in range(0x20, 0x7F)) + "".join(sorted(set("".join(words))))


def _rename(font) -> None:
    """Give the font the name ``FAMILY`` (and the style it has), leaving its copyright and its licence as they are."""
    plain = FAMILY.replace(" ", "")
    names = {1: FAMILY, 2: STYLE, 3: f"{plain}-{STYLE}", 4: f"{FAMILY} {STYLE}", 6: f"{plain}-{STYLE}",
             16: FAMILY, 17: STYLE, 18: f"{FAMILY} {STYLE}", 21: FAMILY, 22: STYLE}
    table = font["name"]
    for record in list(table.names):
        if record.nameID in names:
            table.setName(names[record.nameID], record.nameID, record.platformID, record.platEncID, record.langID)


def make(source: Path, theme: presenter.Theme) -> bytes:
    """The part of the font ``source`` that holds ``letters(theme)``, as a TrueType or OpenType file."""
    from fontTools import subset            # here and not above: nothing else in this repository needs it
    options = subset.Options()
    options.hinting = False                  # the page draws these words at 13 to 22 pixels, smoothed: unhinted is as well
    options.layout_features = []             # names are written letter by letter: no feature of the font is needed
    font = subset.load_font(str(source), options)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=letters(theme))
    subsetter.subset(font)
    _rename(font)
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def lacking(data: bytes, theme: presenter.Theme) -> str:
    """The letters of ``letters(theme)`` that the font in ``data`` does not have."""
    from fontTools.ttLib import TTFont
    cmap = TTFont(io.BytesIO(data)).getBestCmap()
    return "".join(sorted({letter for letter in letters(theme) if ord(letter) not in cmap}))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    theme = presenter.Theme.load()
    if "--check" in argv:
        if not OUT.is_file():
            print(f"{OUT.relative_to(ROOT)} is not here")
            return 1
        data = OUT.read_bytes()
        from fontTools.ttLib import TTFont
        family = TTFont(io.BytesIO(data))["name"].getDebugName(1)
        missing = lacking(data, theme)
        print(f"{OUT.relative_to(ROOT)}: {len(data) / 1024:.0f} KB, family {family!r}"
              + (f"; no letter of the words of the page is missing" if not missing else f"; missing: {missing}"))
        return 1 if missing or family != FAMILY else 0
    where = argv[argv.index("--from") + 1] if "--from" in argv and argv.index("--from") + 1 < len(argv) else ""
    if not where:
        print(__doc__)
        return 2
    data = make(Path(where).expanduser().resolve(), theme)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(data)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(data) / 1024:.0f} KB, {len(letters(theme))} letters, family {FAMILY!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
