"""Take the faces of the theme's cards and measure the blanks in them: ``pokeshark/themes/sanguosha/art/faces.json``.

    python tools/make_faces.py --from <the folder the faces were given in> [--ui <the folder of the UI kit>]
                                                                              # takes them, measures them, writes the file
    python tools/make_faces.py --check                                         # says whether the file is what the pictures give
    python tools/make_faces.py --from <the folder> --check [--ui <the folder>]  # ... and whether the pictures are the files given

The faces of the cards -- the whole front of a card as the theme shows it, since 2026-12-20 -- are given, not made
here: a folder of one PNG a card (504 x 704, 63:88), each with the picture, its title, and two blanks a page fills
in: a pill at the top left, for the sign of the suit and the rank, and -- on a weapon and on a mount -- a round seal
at the bottom right, for the number the card is played with.  ``NOTICE.md`` says where they come from.

A face is named here as the rules name its kind (``art/card/shan.png``): by the card's Chinese name where the data
has that card (``CARD_KIND_BY_NAME``), else by the id ``GIVEN`` gives the kinds the rules do not have yet.  Where the
blanks are is not written by hand: this tool finds them in each picture -- the pill as the smooth region its fill is
(the outline about it is a step from one pixel to the next); the seal, on a card that has one, as the bright disc
with a darker ring round it -- and writes where each is, in the pixels of the picture, with the hash of the file it
measured.  ``find_art`` reads the file (``pokeshark/presenter.py``); a page draws the sign and the rank inside the
pill and the number inside the seal (``ui/card.py``, ``shark.js``).

The UI kit the user gave the day after (``--ui``: 2026-12-20, the 「翡翠秘境」 kit) gives two more pictures of the theme,
taken the same way and noted in the same file under ``ui``: what lies under the page (``art/table.png``) and the back of a
card (``art/card_back.png``: one of the pack's pictures, 63:88, keeping the dark of its corners in the pack's round, which
the pages cut it by).

Needs Pillow; nothing else in this repository does but ``make_art.py``.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import deque
from collections.abc import Mapping
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pokeshark.data import cards as card_data  # noqa: E402

OUT = ROOT / "pokeshark" / "themes" / "sanguosha" / "art"
FILE = OUT / "faces.json"
SIZE = (504, 704)
"""The sides of every face, in pixels."""
ROUND = 38
"""The radius of a face's own rounded corner, in pixels: the pictures keep a little of the dark backdrop in their
corners, and a page cuts a face by this round -- a little more than the corner the pictures draw, so that the dark
never shows."""
PACK = "cards.json"
"""The file of the folder the faces were given in that names them: ``name``, ``file``, ``type``."""
UI = {"table": ("assets/table_background.png", "table.png"), "card_back": ("assets/card_back.png", "card_back.png")}
"""The pictures of the UI kit, by what the theme asks for (``presenter.ART_KINDS``): where the kit keeps each and the name
the theme keeps it under."""
UI_SIZE = {"table": (1920, 1080), "card_back": SIZE}
"""The size of each, as the kit's README says of it."""
GIVEN = {
    "火杀": ("fire_sha", False), "雷杀": ("thunder_sha", False), "酒": ("jiu", False),
    "火攻": ("fire_attack", False), "铁索连环": ("iron_chain", False), "兵粮寸断": ("supply_shortage", False),
    "古锭刀": ("guding_blade", True), "朱雀羽扇": ("vermilion_fan", True),
    "白银狮子": ("silver_lion", False), "藤甲": ("vine_armor", False),
    "骅骝": ("hualiu", True),
}
"""The cards of the pack the rules do not have yet: the id their kind will take, and whether theirs is a card with a
seal (a weapon or a mount).  Their faces are taken too: a page shows one as soon as a card of that kind is dealt.  A
kind that is added under another id takes its face's name here, or the file is renamed."""
SEALED = ("weapon", "horse_plus_one", "horse_minus_one")
"""The slots of the cards that have a seal on their face: a weapon (its attack range) and a mount (how it changes
distance)."""


def sealed(kind_id: str) -> bool:
    """Whether a card of the kind ``kind_id`` has a seal on its face."""
    kind = card_data.CARD_KIND_BY_ID.get(kind_id)
    if kind is not None:
        return kind.subtype in SEALED
    return any(face_id == kind_id and has_seal for face_id, has_seal in GIVEN.values())


# -- the pill -----------------------------------------------------------------------------------------------------------

STEP = 14
"""How much a pixel of the fill of a pill may differ from the one next to it, in a channel: the paper's grain is under
it and the outline over."""
PILL_BOX = (12, 14, 215, 120)
"""Where the pill of a face lies, in pixels of ``SIZE``.  The fill is looked for inside it, and it is no pill where it
reaches the edge of the box (it ran out through the outline)."""
PILL_START = (106, 61)
"""A pixel in the middle of the fill of the pill."""
PILL_LEAST = 3000
"""How many pixels the fill of a pill has at least."""

# -- the seal -----------------------------------------------------------------------------------------------------------

SEAL_AT = (430, 614)
"""About where the middle of a seal stands, in pixels of ``SIZE``."""
SEAL_NEAR = 21
"""How far from ``SEAL_AT`` the middle of a seal may stand."""
DISC = (34, 52)
"""Between which radii, in pixels, the paper of a seal's disc ends."""
INSIDE = 2
"""How far inside the line where the paper ends the disc is taken to end: nothing is written over the darker rim of
the disc."""
PAPER = 20
"""How much a pixel of the paper may differ from the colour at the middle of the disc, in a channel, and still be of
it: the paper's grain is under it, the ring and what lies about the seal over."""
SAMPLES = 36
"""The points a circle is looked at on."""
LEAST = 24
"""How many of them, at the least, have the paper inside the circle and not outside for the circle to be a seal's."""
AHEAD = 2
"""How far inside a circle and outside it its points are looked at."""


def _colour(pixels, x: float, y: float) -> tuple[int, int, int]:
    x, y = int(round(x)), int(round(y))
    return pixels[x, y][:3] if 0 <= x < SIZE[0] and 0 <= y < SIZE[1] else (0, 0, 0)     # outside the picture: dark


def _near(pixels, x: float, y: float, colour) -> bool:
    red, green, blue = _colour(pixels, x, y)
    return max(abs(red - colour[0]), abs(green - colour[1]), abs(blue - colour[2])) < PAPER


def _middle(pixels, cx: float, cy: float) -> tuple[float, float, float]:
    """The colour of the middle of a disc: the mean of a small square about ``(cx, cy)``."""
    red = green = blue = 0
    for x in range(int(cx) - 4, int(cx) + 5):
        for y in range(int(cy) - 4, int(cy) + 5):
            colour = pixels[x, y]
            red, green, blue = red + colour[0], green + colour[1], blue + colour[2]
    return red / 81, green / 81, blue / 81


def _ends(pixels, cx: float, cy: float, radius: float, colour, angles) -> int:
    """Of the points on the circle of ``radius`` about ``(cx, cy)``, how many have the paper ``colour`` a little inside
    the circle and something else a little outside: all of them where it is the circle where the paper of a seal ends."""
    return sum(_near(pixels, cx + (radius - AHEAD) * cos, cy + (radius - AHEAD) * sin, colour)
               and not _near(pixels, cx + (radius + AHEAD) * cos, cy + (radius + AHEAD) * sin, colour)
               for cos, sin in angles)


def seal(pixels) -> list:
    """The seal of a face that has one, ``pixels`` being its picture's: ``[cx, cy, radius]`` of its disc -- the circle
    about which the paper of the disc ends at the most points all round, looked for about ``SEAL_AT``, finer and finer.
    Where none is found the tool stops: a card with a seal is drawn with one."""
    angles = [(math.cos(index * 2 * math.pi / SAMPLES), math.sin(index * 2 * math.pi / SAMPLES)) for index in range(SAMPLES)]
    best = None
    for dy in range(-SEAL_NEAR, SEAL_NEAR + 1, 2):
        for dx in range(-SEAL_NEAR, SEAL_NEAR + 1, 2):
            cx, cy, colour = SEAL_AT[0] + dx, SEAL_AT[1] + dy, _middle(pixels, SEAL_AT[0] + dx, SEAL_AT[1] + dy)
            if colour[0] < 180 or colour[2] < 70:
                continue                               # not the light tan of a seal's paper
            for radius in range(DISC[0], DISC[1] + 1, 2):
                ends = _ends(pixels, cx, cy, radius, colour, angles)
                if best is None or ends > best[0]:
                    best = (ends, float(cx), float(cy), float(radius))
    for step, span, reach in ((1, 2, 2), (0.5, 1, 1)):      # fine, then finer, about what was found
        found = None
        for dy in range(-span, span + 1):
            for dx in range(-span, span + 1):
                for edge in range(-reach, reach + 1):
                    cx, cy, radius = best[1] + dx * step, best[2] + dy * step, best[3] + edge * step
                    ends = _ends(pixels, cx, cy, radius, _middle(pixels, cx, cy), angles)
                    if found is None or ends > found[0]:
                        found = (ends, cx, cy, radius)
        best = found
    ends, cx, cy, radius = best
    if ends < LEAST:
        raise SystemExit(f"no seal found where one was looked for (about {SEAL_AT}): the face has none, or the paper of "
                         f"its disc is not one colour with a ring outside it (only {ends} of {SAMPLES} points of the "
                         "circle agree)")
    return [cx, cy, radius - INSIDE]


def measure(pixels, has_seal: bool = False) -> dict:
    """Where the blanks of a face are, ``pixels`` being its picture's; nothing where it has no pill."""
    corner = pill(pixels)
    if corner is None:
        return {}
    return {"corner": corner, "seal": seal(pixels) if has_seal else None}


def pill(pixels) -> list[int] | None:
    """The pill of a face, ``pixels`` being its picture's: ``[left, top, right, bottom]`` of the fill of it -- every
    pixel joined to ``PILL_START`` through steps of less than ``STEP``, its outermost ones.  None where there is no
    such fill: a small one, or one that reaches the edge of ``PILL_BOX``."""
    x0, y0, x1, y1 = PILL_BOX
    width = SIZE[0]
    seen = bytearray(width * SIZE[1])
    queue = deque([PILL_START])
    seen[PILL_START[1] * width + PILL_START[0]] = 1
    count, left, right, top, bottom = 0, PILL_START[0], PILL_START[0], PILL_START[1], PILL_START[1]
    while queue:
        x, y = queue.popleft()
        count += 1
        colour = pixels[x, y]
        left, right, top, bottom = min(left, x), max(right, x), min(top, y), max(bottom, y)
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if x0 <= nx < x1 and y0 <= ny < y1 and not seen[ny * width + nx]:
                other = pixels[nx, ny]
                if max(abs(other[0] - colour[0]), abs(other[1] - colour[1]), abs(other[2] - colour[2])) < STEP:
                    seen[ny * width + nx] = 1
                    queue.append((nx, ny))
    if count < PILL_LEAST or left <= x0 or right >= x1 - 1 or top <= y0 or bottom >= y1 - 1:
        return None
    return [left, top, right, bottom]


# -- the names of the files, and the file -------------------------------------------------------------------------------


def ids(pack: Path) -> dict[str, str]:
    """By the file of the pack (as its ``cards.json`` names it): the id of the face -- the rules' name of the card's
    kind, or ``GIVEN``'s for a card the rules do not have."""
    names = {kind.name: kind.kind_id for kind in card_data.CARD_KINDS}
    unknown = [name for name in GIVEN if name in names]
    if unknown:
        raise SystemExit(f"GIVEN names cards the data has: {', '.join(unknown)}")
    found = {}
    for card in json.loads((pack / PACK).read_text(encoding="utf-8"))["cards"]:
        kind_id = names.get(card["name"]) or GIVEN.get(card["name"], (None,))[0]
        if kind_id is None:
            continue                                   # a card neither the rules nor GIVEN know: neither taken nor said
        if kind_id in found.values():
            raise SystemExit(f"two cards of the pack are the card {kind_id}")
        found[card["file"]] = kind_id
    return found


def take(pack: Path) -> dict[str, tuple[str, bytes]]:
    """The files of the pack by the id of the face each is, read as they are; each is checked to be a face."""
    found = {}
    for source, kind_id in ids(pack).items():
        path = pack / source
        with Image.open(path) as opened:
            image = opened.convert("RGB")
            if image.size != SIZE:
                raise SystemExit(f"{source} is {image.size[0]} x {image.size[1]}: a face is {SIZE[0]} x {SIZE[1]}")
            if pill(image.load()) is None:
                raise SystemExit(f"{source} has no pill at its top left: not taken as the face of {kind_id}")
        found[kind_id] = (source, path.read_bytes())
    return found


def take_ui(kit: Path) -> dict[str, tuple[str, bytes]]:
    """The files of the UI kit ``kit`` by what the theme asks for (``UI``), read as they are; each is checked to be a
    picture of the size the kit says of it."""
    found = {}
    for kind, (source, _) in UI.items():
        path = kit / source
        if not path.is_file():
            raise SystemExit(f"the UI kit has no {source}")
        with Image.open(path) as opened:
            if opened.size != UI_SIZE[kind]:
                raise SystemExit(f"{source} is {opened.size[0]} x {opened.size[1]}: the kit says {UI_SIZE[kind]}")
        found[kind] = (source, path.read_bytes())
    return found


def build(sources: dict[str, str] | None = None, ui_sources: Mapping[str, str] | None = None) -> tuple[dict, list[str]]:
    """What ``faces.json`` holds, from the pictures in the theme's ``card`` directory: ``faces`` by id -- each the file
    it is, the file of the pack it was given as (``sources``; where that is known), its hash, and where its blanks are
    --; ``ui``, the pictures of the UI kit that are there (each its file, the file of the kit it was given as where
    that is known, its hash and its size); and the pictures among the faces that are not faces (not 63:88, or without
    a pill at the top left)."""
    faces, others = {}, []
    for path in sorted((OUT / "card").glob("*.png")):
        with Image.open(path) as opened:
            image = opened.convert("RGB")
            width, height = image.size
            blanks = measure(image.load(), sealed(path.stem)) if abs(width * 88 - height * 63) <= 63 else {}
        if not blanks:
            others.append(path.name)
            continue
        faces[path.stem] = {"file": f"card/{path.name}"}
        if sources and path.stem in sources:
            faces[path.stem]["source"] = sources[path.stem]
        faces[path.stem]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        faces[path.stem].update(blanks)
    ui = {}
    for kind, (_, name) in UI.items():
        path = OUT / name
        if not path.is_file():
            continue                                   # a theme that has not taken the kit's picture: nothing is said of it
        said = {"file": name}
        if ui_sources and kind in ui_sources:
            said["source"] = ui_sources[kind]
        said["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        said["size"] = list(UI_SIZE[kind])
        ui[kind] = said
    return {"size": list(SIZE), "round": ROUND, "ui": ui, "faces": faces}, others


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    where, kit = _after(argv, "--from"), _after(argv, "--ui")
    check = "--check" in argv
    if not where and not kit and not check:
        print(__doc__)
        return 2
    taken = take(Path(where).expanduser().resolve()) if where else None      # the pack's files, by the id of each face
    if taken is not None and not check:
        # the faces go where the theme keeps them, as they are
        (OUT / "card").mkdir(parents=True, exist_ok=True)
        for kind_id, (_, data) in taken.items():
            (OUT / "card" / f"{kind_id}.png").write_bytes(data)
    ui_taken = take_ui(Path(kit).expanduser().resolve()) if kit else None    # the UI kit's pictures
    if ui_taken is not None and not check:
        for kind, (_, data) in ui_taken.items():
            (OUT / UI[kind][1]).write_bytes(data)
        for stale in ("table.jpg", "key.png", "key_gold.png"):               # taken from elsewhere until the day of the kit
            (OUT / stale).unlink(missing_ok=True)
    current = json.loads(FILE.read_text(encoding="utf-8")) if check and FILE.is_file() else None
    if taken is not None:
        sources = {kind_id: source for kind_id, (source, _) in taken.items()}
    elif current is not None:
        sources = {kind_id: face["source"] for kind_id, face in current["faces"].items() if "source" in face}
    else:
        sources = None
    if ui_taken is not None:
        ui_sources = {kind: source for kind, (source, _) in ui_taken.items()}
    elif current is not None:
        ui_sources = {kind: said["source"] for kind, said in current.get("ui", {}).items() if "source" in said}
    else:
        ui_sources = None
    made, others = build(sources, ui_sources)
    if check:
        wrong = []
        if taken is not None:
            for kind_id, (source, data) in taken.items():
                path = OUT / "card" / f"{kind_id}.png"
                if not path.is_file() or path.read_bytes() != data:
                    wrong.append(f"card/{kind_id}.png is not the pack's {source}")
        if ui_taken is not None:
            for kind, (source, data) in ui_taken.items():
                path = OUT / UI[kind][1]
                if not path.is_file() or path.read_bytes() != data:
                    wrong.append(f"{UI[kind][1]} is not the kit's {source}")
        if current != made:
            wrong.append(f"{FILE.relative_to(ROOT)} is not what the pictures give")
        print(f"{len(made['faces'])} faces in card/, {len(others)} picture(s) there that are not faces, "
              f"{len(made['ui'])} picture(s) of the UI kit"
              + (f"; differ or are missing: {', '.join(wrong)}" if wrong else ""))
        return 1 if wrong else 0
    FILE.write_text(json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {FILE.relative_to(ROOT)}: {len(made['faces'])} faces, {len(made['ui'])} pictures of the UI kit"
          + (f"; not faces, left as they are: {', '.join(others)}" if others else ""))
    return 0


def _after(argv: list[str], flag: str) -> str:
    """What stands after ``flag`` in ``argv``, or nothing."""
    return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else ""


if __name__ == "__main__":
    raise SystemExit(main())
