"""Make the art of the default theme, ``pokeshark/themes/sanguosha/art/``, from pictures that may be redistributed.

    python tools/make_art.py --from <a checkout of pixel-sanguosha>            # writes the files
    python tools/make_art.py --from <a checkout of pixel-sanguosha> --check    # says whether they are what it gives

Only pictures whose licence was declared are taken, and only under the terms it was declared on: the upstream
repository keeps a manifest of its assets (``docs/release/runtime-assets.json``: a SHA-256, a licence and a
status for every file), and this tool refuses a picture that the manifest does not give as ``CC-BY-4.0`` and
``redistributable``, or whose hash is not the one the manifest notes.  ``NOTICE.md`` says what was taken and how it
was changed; a page finds what is here by name (``pokeshark/presenter.py``, ``find_art``): a hero whose picture is
not in this directory is drawn without one.

Since 2026-12-20 only the portraits of the twenty-five standard heroes are made here.  The faces of the cards are not
made and none is taken from the upstream: ``card/<id>.png`` is the whole front of a card out of the pack the user gave
(``tools/make_faces.py`` writes them and ``faces.json``, which says where their blanks are); until that day this tool
took the picture in the middle of 14 fronts the manifest declares -- 桃, 闪 and twelve tricks, 200 x 200, in a window of
the page's own card --, and those files are gone.  The same day the user gave a UI kit (``tools/make_faces.py --ui``):
its table (``table.png``) and its back of a card (``card_back.png``) are the theme's now, and with them the table, the
back and the two frames of the keys this tool took from the upstream until then (``table.jpg``, ``card_back.png``,
``key.png``, ``key_gold.png``) are gone: the keys are drawn by the stylesheets of the pages, as a theme without art
draws them.  The heroes of the wild kingdom have no portrait here and none is looked for: the host keeps their
sprites (``ui/art.py``, ``sprite:``).

Needs Pillow; nothing else in this repository does but ``make_faces.py``.  What comes out is smaller than what went in:

* ``hero/<id>.png``   the head and shoulders of a hero's half-body portrait, 232 x 320, as large as a seat's
                      plate shows it at twice the size
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pokeshark.data import heroes as hero_data  # noqa: E402

OUT = ROOT / "pokeshark" / "themes" / "sanguosha" / "art"
MANIFEST = "docs/release/runtime-assets.json"
LICENCE, STATUS = "CC-BY-4.0", "redistributable"
"""What a picture has to be declared in the manifest before it is taken."""

HERO_SIZE = (232, 320)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _source(upstream: Path, manifest: dict, relative: str) -> Image.Image:
    """The picture at ``relative`` of the upstream checkout, opened -- only when the manifest gives it as
    ``LICENCE`` / ``STATUS`` and its hash is the one the manifest notes."""
    entry = manifest.get(relative)
    if entry is None:
        raise SystemExit(f"the manifest of the upstream does not know {relative}")
    if entry.get("license") != LICENCE or entry.get("status") != STATUS:
        raise SystemExit(f"{relative} is {entry.get('license')} / {entry.get('status')} upstream: not taken")
    data = (upstream / relative).read_bytes()
    if _digest(data) != entry["sha256"]:
        raise SystemExit(f"{relative} is not the file the manifest notes (another hash): not taken")
    return Image.open(io.BytesIO(data))


def head_crop(portrait: Image.Image, aspect: float, share: float = 0.64) -> Image.Image:
    """The head and shoulders of a half-body portrait: a box of ``aspect`` (wide over tall), as tall as ``share`` of
    the figure from its top, centred on the figure.  What is around the figure is transparent and is left out."""
    portrait = portrait.convert("RGBA")
    box = portrait.getchannel("A").getbbox() or (0, 0, portrait.width, portrait.height)
    height = round((box[3] - box[1]) * share)
    width = round(height * aspect)
    centre = (box[0] + box[2]) // 2
    left = max(0, min(portrait.width - width, centre - width // 2))
    crop = portrait.crop((left, box[1], left + width, box[1] + height))
    page = Image.new("RGBA", crop.size, (0, 0, 0, 0))
    page.alpha_composite(crop)
    return page


def png(image: Image.Image) -> bytes:
    """A picture as a PNG: in 256 colours when that is smaller (these are pixel paintings: shrinking them blends
    neighbouring colours, and no eye tells 256 of them from the thousands the blend makes)."""
    plain = io.BytesIO()
    image.save(plain, "PNG", optimize=True)
    smaller = io.BytesIO()
    image.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(
        smaller, "PNG", optimize=True)
    return smaller.getvalue() if smaller.tell() < plain.tell() else plain.getvalue()


def make(upstream: Path) -> dict[str, bytes]:
    """Every file of the theme's art, by its name under ``OUT``, from the checkout ``upstream``."""
    manifest = {entry["path"]: entry for entry in json.loads((upstream / MANIFEST).read_text(encoding="utf-8"))["files"]}
    made = {}
    # the heroes: the half-body portraits, under the word of their kingdom
    folders = sorted((upstream / "assets/references/武将牌").glob("*-半身"))
    for hero in hero_data.STANDARD_HEROES:            # the wild kingdom's heroes have no portrait here (the host's sprites)
        found = [folder / f"{hero.name}半身.png" for folder in folders if (folder / f"{hero.name}半身.png").is_file()]
        if len(found) != 1:
            raise SystemExit(f"the upstream has {len(found)} half-body portraits of {hero.name}")
        picture = head_crop(_source(upstream, manifest, str(found[0].relative_to(upstream))),
                            HERO_SIZE[0] / HERO_SIZE[1]).resize(HERO_SIZE, Image.LANCZOS)
        made[f"hero/{hero.hero_id}.png"] = png(picture)
    return made


def same(name: str, data: bytes, path: Path) -> bool:
    """Whether the file ``path`` shows what ``data`` would write: the same picture, not necessarily the same bytes
    (another version of the encoder writes the same picture in other bytes)."""
    if not path.is_file():
        return False
    if path.suffix not in (".png", ".jpg"):
        return path.read_bytes() == data
    have, want = Image.open(path).convert("RGBA"), Image.open(io.BytesIO(data)).convert("RGBA")
    if have.size != want.size:
        return False
    if path.suffix == ".png":
        return have.tobytes() == want.tobytes()
    return max(abs(a - b) for a, b in zip(have.tobytes(), want.tobytes())) <= 8


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    where = argv[argv.index("--from") + 1] if "--from" in argv and argv.index("--from") + 1 < len(argv) else ""
    if not where:
        print(__doc__)
        return 2
    made = make(Path(where).expanduser().resolve())
    if "--check" in argv:
        other = [name for name, data in sorted(made.items()) if not same(name, data, OUT / name)]
        print(f"{len(made) - len(other)} of {len(made)} files of {OUT.relative_to(ROOT)} are the ones the upstream gives"
              + (f"; differ or are missing: {', '.join(other)}" if other else ""))
        return 1 if other else 0
    for name, data in sorted(made.items()):
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(f"wrote {len(made)} files to {OUT.relative_to(ROOT)}: {sum(len(data) for data in made.values()) / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
