"""One seat of the table as it is drawn: a card led by the portrait of its hero.

The portrait stands over half the card.  On it, in its corners, are the seat's kingdom and its role as badges; under it
its hero's name, then its vigour as a row of points -- a dot for every point it has at most, the first ones filled and
the rest hollow, and ``x/y`` only once there are more than ``POINTS`` -- with how many cards the seat holds at the
right of that row; then what it has equipped, a chip for each card that is there and, where none is, the word of the
slot in grey and no chip (2026-12-12, the user's sixth list: the equipment of a card that held nothing left an
unnatural blank; from 2026-12-11 nothing was drawn there, and before that a line and a word, which the review found
untidy).  A letter for every card
lying in the judgement area and the marks the skills of the wild kingdom left on the seat (``seat["chips"]``,
``presenter.seat_marks``) stand in a row over the foot of the portrait, as many as fit; what the mouse resting on one
says is in ``tip``.  A seat that has fallen has 阵亡 over its portrait and is darkened; when it loses vigour, what the
rules said of it stands for a moment on a band over the portrait (``hit``).  A seat whose card is turned over has its
portrait hatched; a card of its equipment marked 切裂 has its name struck out.

The edge of the card says what the seat is to the action, and nothing else (the review of 2026-12-11: kingdom, role
and selection were told by one edge): the seat whose turn it is has a golden edge and a mark over the middle of its top;
while a card or a skill is chosen that can be for a seat, the seats it can be for are outlined in blue outside the
card -- nothing in it moves -- and may be clicked (``set_choosing``, ``clicked``); those chosen have a blue edge and a
mark over the portrait.

While a card of the hand is dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用; ``set_drop``): a seat the
card can be let go on is outlined as one that can be clicked; the seat the card is over and can be let go on goes half-seen, lit round
its card in the colour of what can be chosen (拖动到合法目标上时，会虚化该角色牌); a seat the card is over and cannot be let go on is
washed in light red and wears the sign that says no over its portrait (非法目标则加一个小标识（如禁止符号）或将角色牌浅红色虚化).

The marks of identity (2026-12-29, the user's word: 标记身份，可选自动 或 手动; ``presenter.RoleMarks``): where the page marks the
identities it cannot see, the label of a hidden role shows the mark instead of the question mark -- a guess by the automatic way
(``AUTO``: the colour of the role seen through a little, a dashed rim of light, and a question mark for its sign) or the player's
own (``MANUAL``: the word in the colour of the role on the dark of the card, a dashed rim of that colour and a caret).  Where the
player marks by hand, the label of every seat that can be marked OPENS A PICKER, marked or not (``ui/pick.py``: four boxes the size of
the label, the first over the label itself -- the user's second word of that day, 2026-12-29; until then a menu listed the roles): its
question mark has the caret too, a click on it is ``role_clicked`` and not the click of the plate, and what the mouse resting on it says
is ``MARK_TIP``.

Two sizes, one drawing (``SPECS``): the standard card, and the compact one for a table that has not the room.

A third shape, since 2026-12-20 (the user's UI kit, whose own cards are laid this way: 角色区域使用横向信息卡片): the broad
card (``BROAD``, ``broad``) -- the portrait square at the left, as large as the table has room for, and the name, the vigour
and the equipment in a column beside it, their rows as tall as the portrait less a lead (``rows_of``, ``across`` of
``Spec``).  The drawing is the same for all three: it asks where the rows go.
"""

from __future__ import annotations

import math
from html import escape
from typing import NamedTuple

from PyQt5.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import QHBoxLayout, QLabel, QToolTip, QVBoxLayout, QWidget

from pokeshark import presenter

from . import art, theme
from .card import draw_suit

STANDARD = "standard"
COMPACT = "compact"
BROAD = "broad"
"""How a broad card is named by ``SeatPlate.kind``; its measures are made for the room there is (``broad``)."""
NAMED, AUTO, MANUAL, UNKNOWN = "named", "auto", "manual", "unknown"
"""What the label of a role is: the role where it is known (``NAMED``), a mark of identity by the automatic way (``AUTO``) or the
player's own (``MANUAL``), or the question mark of a hidden role that nothing marks (``UNKNOWN``)."""
CARET = 7
"""How much room the caret of a label that opens the picker of the marks takes, in pixels."""
MARK_TIP = "点一下，在身份牌旁边选一个身份标上（只是给自己看的记号）"
"""What the label of a seat that can be marked says while the mouse rests on it, where the player marks by hand."""
BELIEFS = "电脑的判断："
"""Before what the automatic way believes of a seat, in the tool tip of its card."""


class Spec(NamedTuple):
    """The measures of a card, in pixels."""

    width: int
    height: int
    edge: int             # between the card's edge and what is drawn in it
    portrait: int         # how tall the window of the portrait is
    name: int             # the pixel size of the hero's name
    name_row: int
    vigour_row: int
    dot: int              # the diameter of a point of vigour
    dot_step: int         # from one point of vigour to the next
    equip_rows: int
    equip_row: int
    equip_named: bool     # the chips of equipment say the name of the card
    badge: int            # how tall a badge is
    badge_px: int
    chip: int             # how tall a chip of the marks is
    chip_px: int
    judge: int            # the side of the tile of a judgement card
    radius: int
    across: int = 0       # how wide the window of the portrait is where the rows stand beside it (a broad card); 0 where
                          # they stand under it and the window is as wide as the card


SPECS = {
    STANDARD: Spec(width=140, height=176, edge=6, portrait=88, name=16, name_row=20, vigour_row=18, dot=12,
                   dot_step=15, equip_rows=2, equip_row=18, equip_named=True, badge=18, badge_px=11, chip=13,
                   chip_px=9, judge=14, radius=10),
    COMPACT: Spec(width=108, height=108, edge=4, portrait=52, name=14, name_row=18, vigour_row=16, dot=10,
                  dot_step=13, equip_rows=1, equip_row=14, equip_named=False, badge=15, badge_px=10, chip=12,
                  chip_px=9, judge=12, radius=8),
}
PAD = 3
"""The room round the card for what is drawn outside it: the outline of a seat that can be chosen, the mark of the
seat whose turn it is."""
WIDTH = SPECS[STANDARD].width + 2 * PAD
HEIGHT = SPECS[STANDARD].height + 2 * PAD
"""The size of the card of a seat: the standard one, with its room."""
BROAD_LEAD = 8
"""Between the portrait of a broad card and the column of its rows."""
BROAD_SIDE = 136
"""How wide the column of the rows of a broad card is: two chips of equipment 66 wide beside each other, each with room for
the sign, the rank and a name of four letters."""
BROAD_FRAME = 2 * SPECS[STANDARD].edge + BROAD_LEAD + BROAD_SIDE
"""What a broad card is wider than its portrait: its two edges, the lead and the column of its rows."""
BROAD_CHIP = 30
"""How tall the chip of an equipment card is at the most on a broad card: its rows grow with the portrait, the chip does
not past this (the kit's own slot), and stands in the middle of its cell."""


def _clamp(least: int, value: int, most: int) -> int:
    return max(least, min(most, value))


def broad(portrait: int) -> Spec:
    """The measures of a broad card whose portrait is ``portrait`` pixels square (as large as the table has room for,
    ``table_view.broad_portrait``): the card is ``BROAD_FRAME`` wider and 12 taller than that.  The rows fill the height of
    the portrait less the lead -- a quarter for the name, a fifth for the vigour, the rest for the two rows of equipment --,
    and what is written in them grows with the portrait, between what the compact card and a card twice the standard one
    write."""
    tall = portrait - BROAD_LEAD
    name_row, vigour_row = round(tall * 0.25), round(tall * 0.2)
    return Spec(width=portrait + BROAD_FRAME, height=portrait + 12, edge=6, portrait=portrait,
                name=_clamp(14, round(portrait * 0.18), 22), name_row=name_row, vigour_row=vigour_row,
                dot=_clamp(9, round(portrait * 0.11), 16), dot_step=_clamp(12, round(portrait * 0.145), 20),
                equip_rows=2, equip_row=(tall - name_row - vigour_row) // 2, equip_named=True,
                badge=_clamp(15, round(portrait * 0.2), 22), badge_px=_clamp(10, round(portrait * 0.125), 13),
                chip=_clamp(11, round(portrait * 0.14), 15), chip_px=_clamp(9, round(portrait * 0.11), 11),
                judge=_clamp(12, round(portrait * 0.16), 18), radius=10, across=portrait)


def spec_of(kind) -> Spec:
    """The measures of a card of the kind ``kind``: a name of ``SPECS`` (``STANDARD``, ``COMPACT``) or the measures of a
    broad card themselves."""
    return kind if isinstance(kind, Spec) else SPECS[kind]
POINTS = 5
"""How many points of vigour are drawn as dots; more than that is written x/y."""
JUDGE_SHOWN = 2          # how many judgement cards have a letter of their own
JUDGE_COLOUR = "#b9a0dc"
MARK_FONT = 9            # the pixel size of a chip's word
MARK_GAP = 3             # between two chips of a mark
MARK_PAD = 6             # what a chip adds to the width of its word
MARK_COLOURS = {"turned": "danger", "cut": "danger", "pile": "accent", "state": "muted", "environment": "environment"}
DROP_CAN, DROP_OVER, DROP_NO = "can", "over", "no"
"""What a seat's card says of the card of the hand being dragged (``SeatPlate.set_drop``): ``""`` nothing; ``can`` the card can be let
go on it; ``over`` the card is over it now and can be let go; ``no`` the card is over it now and cannot."""
DROP_OPACITY = 0.45
"""How seen the card of a seat is while the dragged card is over it and can be let go on it: as a settlement that is done stands on the
stage (``fx.SETTLED_OPACITY``)."""
DROP_WASH = (207, 118, 101, 96)
"""The light red a seat's card is washed in while the dragged card is over it and cannot be let go on it: the colour of danger, a third
seen."""
DROP_SIGN = 0.62
"""The side of the sign that says no, as a share of the lesser side of the portrait (its ground is a little larger)."""
HAND_FONT = 12           # the pixel size of how many cards the seat holds
HAND_ICON = (10, 11)     # the room the shape before that number takes -- two cards, one behind the other -- and how tall they are
HAND_GAP = 3             # between the shape and the number
GLYPH = 9                # the side of the sign of the suit on a chip of equipment
EQUIP_FONT = 11          # the pixel size of the name of the card on a chip of the standard card
EQUIP_RANK_FONT = 9      # the pixel size of the rank there, where the name stands beside it
BARE_RANK_FONT = 10      # the pixel size of the rank on a chip of the compact card, which names no card
GHOST_FONT = 10          # the pixel size of the word of a slot of equipment that holds nothing
LONG_FONTS = (10, 9)
"""The pixel size of the name of a card of four letters on a chip of equipment, and of one of five: in ``EQUIP_FONT``
the four would not fit whole (2026-12-12: 诸葛连弩 came out as 诸葛…).  The five never fit whole: the chip says what
it can and the tool tip says the rest."""
CHIP_LEAD = 2            # from the left edge of a chip that names its card to the sign of the suit
EMPTY_DOT, EMPTY_EDGE = "#162c26", "#74735a"
"""A point of vigour the seat has not: the kit's hollow point (``.sk-dot`` of shark.css)."""
EMPTY_DOT, EMPTY_EDGE = "#162c26", "#74735a"
"""A point of vigour the seat has not: the kit's hollow point (``.sk-dot`` of shark.css)."""
CHIP_FILL = (8, 26, 22, 150)
BAND_FILL = (8, 26, 22, 227)
SPRITE_ALIASES = {"porygonz": "porygon-z", "landorus": "landorus-therian", "hooh": "ho-oh"}
"""The heroes of the wild kingdom whose sprite the assets keep under another name: 3D龙Z is written with its
hyphen there, the hero of 土地云 is the therian form (灵兽形态) -- the assets keep the incarnate form under
the bare name --, and 凤王 (the pack L00, 2026-12-24) is Ho-Oh there.  ``shark.js`` carries the same table
(``SPRITE_ALIASES``; ``tests/test_shark_client_js.py`` holds them together)."""


def _colour(name: str) -> QColor:
    return QColor(theme.TOKENS[name])


def _dashed(colour: QColor) -> QPen:
    """A pen of one pixel, broken: the rim of a label of role that is a guess or opens the picker (the marks of identity)."""
    pen = QPen(colour, 1)
    pen.setStyle(Qt.CustomDashLine)
    pen.setDashPattern([2.0, 1.6])
    return pen


def _rounded(box: QRectF, radius: float) -> QPainterPath:
    """``box`` with rounded corners, as a path to clip to."""
    path = QPainterPath()
    path.addRoundedRect(box, radius, radius)
    return path


def size_of(kind) -> QSize:
    """The size of the widget of a card of the kind ``kind`` (a name of ``SPECS``, or a broad card's measures), with its
    room."""
    spec = spec_of(kind)
    return QSize(spec.width + 2 * PAD, spec.height + 2 * PAD)


def rows_of(spec: Spec) -> dict[str, QRectF]:
    """Where the rows of a card go, from its own top left corner: the window of the portrait, the name, the vigour and
    the equipment -- under the window, which is as wide as the card, or beside it on a broad card, from a lead past the
    window to the card's edge."""
    inner = spec.width - 2 * spec.edge
    if spec.across:
        portrait = QRectF(spec.edge, spec.edge, spec.across, spec.height - 2 * spec.edge)
        left = portrait.right() + BROAD_LEAD
        inner = spec.width - spec.edge - left
    else:
        portrait = QRectF(spec.edge, spec.edge, inner, spec.portrait)
        left = spec.edge
    top = portrait.top() if spec.across else portrait.bottom()
    name = QRectF(left, top, inner, spec.name_row)
    top += spec.name_row
    vigour = QRectF(left, top, inner, spec.vigour_row)
    top += spec.vigour_row
    equip = QRectF(left, top, inner, spec.equip_row * spec.equip_rows)
    return {"portrait": portrait, "name": name, "vigour": vigour, "equip": equip}


def dot_centres(spec: Spec, points: int) -> list[QPointF]:
    """The centres of the points of vigour of a card, from the left."""
    row = rows_of(spec)["vigour"]
    return [QPointF(row.left() + 1 + spec.dot / 2 + spec.dot_step * index, row.center().y()) for index in range(points)]


def armour_centres(spec: Spec, points: int, armour: int) -> list[QPointF]:
    """The centres of the pips of armour of a card, from the left: after the row of vigour, a pip of armour a
    little over half a point of vigour, a step of its own."""
    row = rows_of(spec)["vigour"]
    start = row.left() + 1 + spec.dot / 2 + spec.dot_step * points + spec.dot * 0.9
    return [QPointF(start + spec.dot * 0.72 * index, row.center().y()) for index in range(armour)]


def equip_cells(spec: Spec) -> list[QRectF]:
    """Where the four slots of equipment go on a card, in the order of the model (``presenter.EQUIP_SLOTS``): the
    standard card two by two, the compact one in a row."""
    zone = rows_of(spec)["equip"]
    columns = 2 if spec.equip_rows == 2 else len(presenter.EQUIP_SLOTS)
    gap = 4 if spec.equip_rows == 2 else 2
    across = (zone.width() - gap * (columns - 1)) / columns
    return [QRectF(zone.left() + (index % columns) * (across + gap), zone.top() + (index // columns) * spec.equip_row,
                   across, spec.equip_row) for index in range(len(presenter.EQUIP_SLOTS))]


def equip_chip(cell: QRectF, spec: Spec) -> QRectF:
    """The chip drawn in a ``cell`` of the equipment for a card that is there: a pixel in from the cell's top and
    bottom; as wide as the cell on a card whose chips name their cards (the name has need of the width), a pixel in
    from its sides on the compact one."""
    side = 0 if spec.equip_named else 1
    height = min(cell.height(), BROAD_CHIP) if spec.across else cell.height()
    return QRectF(cell.left() + side, cell.top() + (cell.height() - height) / 2 + 1, cell.width() - 2 * side, height - 2)


def equip_font(name: str) -> int:
    """The pixel size ``name`` is written at on a chip of equipment (``EQUIP_FONT``, or ``LONG_FONTS`` for a name of
    four letters and one of five)."""
    return EQUIP_FONT if len(name) <= 3 else LONG_FONTS[min(len(name) - 4, len(LONG_FONTS) - 1)]


def sprite_address(hero: dict) -> str | None:
    """The address of the sprite of ``hero`` among the sprites the host gave the page (``ui/art.py``), for a hero the
    theme has no portrait of; None when its name is not one a file can have."""
    name = SPRITE_ALIASES.get(hero["id"], hero["id"])
    return art.SPRITE + name if art.SPRITE_NAME.fullmatch(name) else None


def card_words(card: dict) -> str:
    """A card in a sentence: its name, its suit and rank in brackets (``presenter.card_point``: the sign of the suit),
    then what it does."""
    point = presenter.card_point(card)
    words = f"{card['name']}" + (f"（{point}）" if point else "")
    return words + (f"：{card['text']}" if card.get("text") else "")


def judge_letters(seat: dict) -> list[str]:
    """What stands for the cards in the judgement area of ``seat``: the first letter of each; when there are more
    than ``JUDGE_SHOWN``, the last one counts those that have no letter."""
    letters = [card["name"][:1] for card in seat["judge"]]
    if len(letters) > JUDGE_SHOWN:
        letters = letters[:JUDGE_SHOWN - 1] + [f"+{len(letters) - JUDGE_SHOWN + 1}"]
    return letters


def marks_of(seat: dict, room: int | None = None) -> list[tuple[str, str]]:
    """What the card draws in its row of marks for ``seat``: (kind, word) of each chip from the left as far as they
    fit, and ``("more", "+N")`` counting those that do not (where more than one is left out; the last chip that fits
    gives way to the count where the row has no room for both, and nothing at all is drawn where it has no room even
    for the count).  ``room`` is how many pixels the chips have, from where the first stands; where nothing is said it
    is the whole width inside the edges of the standard card.  How wide a word is depends on the font: a test asserts
    how the chips stand to each other, never their count."""
    marks = seat.get("chips", ())
    font = QFont()
    font.setPixelSize(MARK_FONT)
    font.setBold(True)
    metrics = QFontMetrics(font)
    room = SPECS[STANDARD].width - 2 * SPECS[STANDARD].edge if room is None else room
    width = lambda word: metrics.horizontalAdvance(word) + MARK_PAD    # noqa: E731 - one line, used four times below
    fitted, left, index = [], 0, 0
    while index < len(marks) and left + width(marks[index]["name"]) <= room:
        fitted.append((marks[index]["kind"], marks[index]["name"]))
        left += width(marks[index]["name"]) + MARK_GAP
        index += 1
    left_out = len(marks) - index
    if left_out:
        # ``left`` is where the count would be drawn: after the last chip kept and the gap that follows it (the row is
        # painted a chip and a gap at a time), so the count fits where its own width does (2026-12-12: a gap more was
        # asked of it, and in a row that had room for one chip more the chip was left out)
        while fitted and left + width(f"+{left_out}") > room:
            left -= width(fitted.pop()[1]) + MARK_GAP
            left_out += 1
        if not fitted and left + width(f"+{left_out}") > room:
            return []                        # no room even for the count: nothing is drawn
        fitted.append(("more", f"+{left_out}"))
    return fitted


def _percent(sure: float) -> int:
    """How sure a belief is, in whole percent -- as the web page rounds it (``Math.round``: half up)."""
    return math.floor(sure * 100 + 0.5)


def mark_words(mark: dict) -> str:
    """What a mark of identity says in the line of a seat: by the player's hand it is the mark, by the automatic way a guess -- the
    word of the role and how sure it is (``markWords`` of shark.js writes the same)."""
    if mark["how"] != AUTO:
        return f"标记：{mark['name']}"
    sure = mark.get("sure")
    return f"推测：{mark['name']}" + (f" {_percent(sure)}%" if sure is not None else "")


def beliefs_words(beliefs) -> str:
    """What the automatic way believes of a seat -- the likeliest role first -- or nothing where the model says nothing of it
    (``beliefsWords`` of shark.js)."""
    beliefs = list(beliefs or ())
    return BELIEFS + "　".join(f"{item['name']} {_percent(item['sure'])}%" for item in beliefs) if beliefs else ""


def tooltip_of(seat: dict) -> str:
    """What the seat says when the mouse rests on it, as rich text.  A mark of identity (``seat["mark"]``, where the page marks)
    stands where the role of a seat whose role is known does, and what the automatic way believes of the seat is the last line."""
    hero = seat["hero"]
    mark = seat.get("mark")
    lines = [f"<b>{escape(hero['name'])}</b>　{escape(hero['kingdom_name'])}"
             + (f"　{escape(hero['region'])}" if hero.get("region") else "")
             + (f"　{escape(seat['role_name'])}" if seat["role_name"] else f"　{escape(mark_words(mark))}" if mark else ""),
             f"体力 {seat['hp']}/{seat['max_hp']}"
             + (f"　护甲 {seat['armour']}" if seat.get("armour") else "")
             + f"　手牌 {seat['hand']}"
             + (f"　距离 {seat['distance']}" if not seat["me"] and seat["distance"] is not None else "")]
    skills = [f"【{escape(skill['name'])}】{'主公技，' if skill['lord'] else ''}{escape(skill['text'])}"
              for skill in hero["skills"]]
    if skills:
        lines.append("<br/>".join(skills))
    for where, cards in (("装备", seat["equips"]), ("判定区", seat["judge"])):
        if cards:
            lines.append("<br/>".join(f"{where}：{escape(card_words(card))}" for card in cards))
    marks = [mark for mark in seat.get("chips", ()) if mark.get("tip") and mark["tip"] != mark["name"]]
    if marks:
        # the word of a chip, then what it says -- unless that says the word itself already (an environment set over the
        # seat, the pack 万象天境: 撒菱（…放置，剩余2个回合）：…; ``tooltipOfSeat`` of shark.js writes the same)
        lines.append("<br/>".join(escape(mark["tip"] if mark["tip"].startswith(mark["name"]) else f"{mark['name']}：{mark['tip']}")
                                  for mark in marks))
    believed = beliefs_words(seat.get("beliefs"))
    if believed:
        lines.append(escape(believed))
    return "<br/><br/>".join(lines)


class BenchStrip(QWidget):
    """The bench of the arena (擂台, 2026-12-30): the word 替补 and the heroes that wait to mount MY seat, one
    chip a hero -- the picture the theme has of it beside its name, in the colour of its kingdom --, under my own
    card in the console.  Hidden where the game is not the arena's or the bench has run out; ``set_bench`` takes
    the ``bench`` of my seat's dictionary of the model (``presenter.game_view``)."""

    def __init__(self, pictures: art.Art | None = None, parent=None) -> None:
        super().__init__(parent)
        self._pictures = pictures
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 2, 0, 0)
        row.setSpacing(4)
        word = QLabel("替补")
        word.setObjectName("Detail")
        row.addWidget(word)
        # a chip is the small picture of the hero (the theme's portrait, else the host's sprite of it) beside
        # its name (2026-12-31, the user's word: 精致一点，放一个小图标)
        self._chips: list[QWidget] = []
        self._icons: list[QLabel] = []
        self._labels: list[QLabel] = []
        self._bench: list = []
        for _ in range(2):
            chip = QWidget()
            layout = QHBoxLayout(chip)
            layout.setContentsMargins(4, 1, 8, 1)
            layout.setSpacing(4)
            icon = QLabel()
            icon.setFixedSize(QSize(20, 20))
            icon.setAlignment(Qt.AlignCenter)
            layout.addWidget(icon)
            label = QLabel()
            label.setObjectName("BenchName")
            layout.addWidget(label)
            layout.addStretch(1)
            chip.setObjectName("BenchChip")
            row.addWidget(chip)
            self._chips.append(chip)
            self._icons.append(icon)
            self._labels.append(label)
        row.addStretch(1)
        self.setVisible(False)

    def set_bench(self, bench: list | None, pictures: art.Art | None = None) -> None:
        """The heroes that wait (``hero_view`` dictionaries, mine alone), or None or empty to hide."""
        if pictures is not None:
            self._pictures = pictures
        bench = bench or []
        self._bench = list(bench)
        self.setVisible(bool(bench))
        for at, chip in enumerate(self._chips):
            if at >= len(bench):
                chip.setVisible(False)
                continue
            hero = bench[at]
            name = hero["name"]
            self._labels[at].setText(name)
            address = hero.get("art") or sprite_address(hero)
            picture = art.scaled(self._pictures, address, QSize(20, 20)) if address else None
            if picture is not None:
                self._icons[at].setPixmap(picture)
            else:
                self._icons[at].clear()
            self._icons[at].setVisible(picture is not None)
            chip.setStyleSheet(f"#BenchChip {{ border-left: 4px solid {hero['colour']}; }}")
            tip = hero["kingdom_name"] + "\u3000" + name + "\u3000" + str(hero["hp"]) + " 点体力"
            if hero.get("half_heart"):
                tip += "+½\n" + "\n".join("【" + skill["name"] + "】" + skill["text"] for skill in hero["skills"])
            chip.setToolTip(tip)
            chip.setVisible(True)

    def heroes(self) -> list:
        """The heroes the strip was last given, as the model said them (what a reading of the page reads)."""
        return self._bench


class SeatPlate(QWidget):
    """One seat, a card of the kind ``kind`` (``STANDARD`` or ``COMPACT``) with its room.  ``set_seat`` shows a seat's
    dictionary of the model (``presenter.game_view``); ``set_choosing`` says whether the seat can be clicked for what
    is chosen and whether it is chosen; ``hit`` puts a sentence on the card for a moment.  ``clicked`` carries the id
    of the seat; ``role_clicked`` the id of a seat whose label of role -- one that opens the picker, where the player marks
    the identities by hand -- was clicked."""

    clicked = pyqtSignal(str)
    role_clicked = pyqtSignal(str)

    def __init__(self, parent=None, kind=STANDARD) -> None:
        super().__init__(parent)
        self._spec = spec_of(kind)
        self._kind = BROAD if isinstance(kind, Spec) else kind
        self._seat: dict | None = None
        self._identities = True
        self._marks: dict | None = None       # the model's ``marks`` (how the page marks the identities), or None
        self._role_box = QRect()              # where the label of the role was painted, in the widget's own pixels
        self._targetable = self._targeted = False
        self._under_mouse = self._pressed = False
        self._role_pressed = False            # the mouse went down on a label that opens the picker and has not come up
        self.setMouseTracking(True)           # the cursor over a label that opens the picker says so before anything is pressed
        self._drop = ""                       # what the card being dragged says of this seat (``set_drop``)
        self._bubble = ""
        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(self._bubble_gone)
        self.setFixedSize(self.card_size())

    def card_size(self) -> QSize:
        """The size of the widget: the card and its room (not ``size``: that is the widget's own)."""
        return size_of(self._spec)

    # -- what is shown ----------------------------------------------------------------------------------------

    def kind(self) -> str:
        """``STANDARD``, ``COMPACT`` or ``BROAD``."""
        return self._kind

    def spec(self) -> Spec:
        """The measures of the card as it is drawn now (a broad card's are its own: ``across`` is its portrait's side)."""
        return self._spec

    def set_kind(self, kind) -> None:
        """Draw the seat as a card of the kind ``kind`` (``STANDARD``, ``COMPACT``, or the measures of a broad card)."""
        spec = spec_of(kind)
        if spec != self._spec:
            self._spec = spec
            self._kind = BROAD if isinstance(kind, Spec) else kind
            self.setFixedSize(self.card_size())
            self.update()

    def seat(self) -> dict | None:
        return self._seat

    def set_seat(self, seat: dict, identities: bool = True, marks: dict | None = None) -> None:
        """Show ``seat``.  ``identities``: the mode has hidden roles, so a seat whose role is not known shows a
        question mark where its role would be.  ``marks``: the model's ``marks`` (the way the page marks the identities,
        ``presenter.RoleMarks``) where it has them -- then the seat's ``mark`` is shown in the place of the question mark,
        and by the way of the player's own hand the label opens the picker of the marks."""
        self._seat = seat
        self._identities = identities
        self._marks = marks
        self.setToolTip(tooltip_of(seat))
        self.update()

    def marks_mode(self) -> str | None:
        """How the page marks the identities (``presenter.AUTO`` or ``presenter.MANUAL``), or None where it marks nothing."""
        return self._marks["mode"] if self._marks else None

    def markable(self) -> bool:
        """Whether the seat can be marked: its identity is hidden, it is not the person's own, and the page marks the identities."""
        return bool(self._marks and self._seat is not None and self._seat.get("markable"))

    def role_look(self) -> str | None:
        """What the label of the role of the seat is (``NAMED``, ``AUTO``, ``MANUAL`` or ``UNKNOWN``), or None where the seat
        has none -- its role is not known and the mode has none to hide."""
        seat = self._seat
        if seat is None:
            return None
        mark = seat.get("mark") if self._marks else None
        if seat["role_name"]:
            return NAMED
        if mark is not None:
            return AUTO if mark["how"] == AUTO else MANUAL
        if self._identities and not seat["me"]:
            return UNKNOWN
        return None

    def role_rect(self) -> QRect:
        """Where the mouse finds the label of the role: the label and some room round it, in the widget's own pixels; empty
        where the seat has no label.  Asked of the card before it was ever painted, it says where the label will go."""
        box = self.role_box()
        return QRect() if box.isEmpty() else box.adjusted(-6, -4, 4, 6)

    def role_box(self) -> QRect:
        """The label of the role's own box, in the widget's own pixels; empty where the seat has no label.  Asked of the card before
        it was ever painted, it says where the label will go (``ui/pick.py`` puts the first of its boxes exactly over it)."""
        box = self._role_box if not self._role_box.isEmpty() else (self._role_label()[3].toRect() if self._role_label() else QRect())
        return QRect(box)

    def badge_font(self) -> QFont:
        """The font a badge of the card is written in (the kingdom's, the role's), of the size the card's kind gives it."""
        badge_font = QFont(self.font())
        badge_font.setPixelSize(self._spec.badge_px)
        badge_font.setBold(True)
        return badge_font

    def _role_label(self) -> tuple[str, str, bool, QRectF] | None:
        """What the label of the role of the seat is and where it goes: its word (a guess carries its question mark), its look
        (``role_look``), whether it opens the picker, and its box over the top right corner of the portrait, in the
        widget's own pixels; None where the seat has no label."""
        seat = self._seat
        if seat is None:
            return None
        mark = seat.get("mark") if self._marks else None
        look = self.role_look()
        if look is None:
            return None
        if look == NAMED:
            role = seat["role_name"]
        elif look in (AUTO, MANUAL):
            role = mark["name"] + ("?" if look == AUTO else "")
        else:
            role = "？"
        listed = self.markable() and self.marks_mode() == MANUAL
        badge_font = QFont(self.font())
        badge_font.setPixelSize(self._spec.badge_px)
        badge_font.setBold(True)
        breadth = QFontMetrics(badge_font).horizontalAdvance(role) + 10 + (CARET if listed else 0)
        window = self.rows()["portrait"]
        return role, look, listed, QRectF(window.right() - 2 - breadth, window.top() + 2, breadth, self._spec.badge)

    def _list_at(self, position: QPoint) -> bool:
        """Whether ``position`` is on a label that opens the picker of the marks."""
        return self.markable() and self.marks_mode() == MANUAL and self.role_rect().contains(position)

    def set_choosing(self, targetable: bool, targeted: bool = False) -> None:
        """``targetable``: the seat can be clicked for what is chosen now; ``targeted``: it is chosen."""
        targetable, targeted = bool(targetable), bool(targetable and targeted)
        if (targetable, targeted) != (self._targetable, self._targeted):
            self._targetable, self._targeted = targetable, targeted
            self.setCursor(Qt.PointingHandCursor if targetable else Qt.ArrowCursor)
            self.update()

    def set_drop(self, state: str) -> None:
        """What the card of the hand being dragged says of this seat (the module says): ``""``, ``DROP_CAN``, ``DROP_OVER`` or
        ``DROP_NO``."""
        if state not in ("", DROP_CAN, DROP_OVER, DROP_NO):
            raise ValueError(f"no such state of a seat under a dragged card: {state!r}")
        if state != self._drop:
            self._drop = state
            self.update()

    def drop(self) -> str:
        """What the card of the hand being dragged says of this seat now (``set_drop``)."""
        return self._drop

    def targetable(self) -> bool:
        """Whether a click on the plate is told (``clicked``) now."""
        return self._targetable

    def targeted(self) -> bool:
        return self._targeted

    def hit(self, text: str, ms: int = 900) -> None:
        """Show ``text`` on the card for ``ms`` milliseconds (how much vigour the seat lost)."""
        self._bubble = text
        self._bubble_timer.start(ms)
        self.update()

    def _bubble_gone(self) -> None:
        self._bubble = ""
        self.update()

    def rows(self) -> dict[str, QRectF]:
        """Where the rows of the card go, in the widget's own pixels."""
        return {name: box.translated(PAD, PAD) for name, box in rows_of(self._spec).items()}

    def card_rect(self) -> QRectF:
        """The card itself, in the widget's own pixels (its room round it left out)."""
        spec = self._spec
        return QRectF(PAD, PAD, spec.width, spec.height)

    # -- painting ---------------------------------------------------------------------------------------------

    def paintEvent(self, _event) -> None:
        seat = self._seat
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        if seat is None:
            return
        spec = self._spec
        pictures = art.of(self)
        hero = seat["hero"]
        rows = self.rows()
        card = self.card_rect()
        radius = spec.radius
        if not seat["alive"]:
            painter.setOpacity(0.55)
        if self._drop == DROP_OVER:
            # the dragged card is over this seat and can be let go on it: half-seen, as a settlement that is done stands on the stage
            painter.setOpacity(DROP_OPACITY)

        # the card
        painter.setPen(Qt.NoPen)
        painter.setBrush(_colour("surface"))
        painter.drawRoundedRect(card, radius, radius)

        # the portrait: the theme's picture of the hero over the whole window, or the sprite the host keeps for it
        # standing whole in the middle, over a ground in the colour of its kingdom
        window = rows["portrait"]
        kingdom = QColor(hero["colour"])
        ground = QLinearGradient(window.topLeft(), window.bottomLeft())
        ground.setColorAt(0.0, kingdom.darker(260))
        ground.setColorAt(1.0, QColor(theme.TOKENS["surface"]))
        painter.setBrush(QBrush(ground))
        painter.drawRoundedRect(window, radius - 2, radius - 2)
        portrait, spread = self._portrait(seat, pictures, window)
        if portrait is not None:
            painter.save()
            painter.setClipPath(_rounded(window, radius - 2))
            if spread:
                # one scaled to cover the window: drawn from the top of the window with its middle over the window's (a
                # portrait is taller than the window and shows its head), at whole pixels (a picture drawn smooth)
                art.in_window(painter, portrait, window, radius - 2,
                              QPointF(round(window.center().x() - portrait.width() / (2 * portrait.devicePixelRatio())),
                                      round(window.top())))
            else:
                painter.drawPixmap(QPointF(window.center().x() - portrait.width() / 2,
                                           window.center().y() - portrait.height() / 2), portrait)
            painter.restore()
        veil = QLinearGradient(window.topLeft(), window.bottomLeft())
        veil.setColorAt(0.0, QColor(17, 44, 38, 0))
        veil.setColorAt(0.55, QColor(17, 44, 38, 40))
        veil.setColorAt(1.0, QColor(17, 44, 38, 235))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(veil))
        painter.save()
        painter.setClipPath(_rounded(window, radius - 2))
        painter.drawRect(window)
        painter.restore()
        if seat.get("turned"):
            # its card lies face down: the portrait is hatched with the colour of the accent, and a chip says so
            painter.save()
            painter.setClipPath(_rounded(window, radius - 2))
            pen = QPen(_colour("accent"), 1)
            pen.setColor(QColor(pen.color().red(), pen.color().green(), pen.color().blue(), 70))
            painter.setPen(pen)
            for offset in range(-int(window.height()), int(window.width()) + int(window.height()), 12):
                painter.drawLine(QPointF(window.left() + offset, window.bottom()), QPointF(window.left() + offset + window.height(), window.top()))
            painter.restore()

        # the kingdom's colour along the left of the card
        stripe = QPainterPath()
        stripe.addRoundedRect(card, radius, radius)
        painter.save()
        painter.setClipPath(stripe)
        painter.setPen(Qt.NoPen)
        painter.setBrush(kingdom)
        painter.drawRect(QRectF(card.left(), card.top(), 3, card.height()))
        painter.restore()
        if self._targetable and self._under_mouse:
            painter.setBrush(QColor(255, 255, 255, 18))
            painter.drawRoundedRect(card, radius, radius)

        # the edge says what the seat is to the action: golden on the seat whose turn it is, blue on one that is chosen
        edge = 2 if (seat["current"] or self._targeted) else 1
        painter.setPen(QPen(_colour("target") if self._targeted else _colour("accent" if seat["current"] else "border"), edge))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(card.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        if (self._targetable and not self._targeted) or self._drop == DROP_CAN:
            pen = QPen(_colour("target"), 1.4)
            pen.setStyle(Qt.DashLine)
            pen.setDashPattern([3, 2])
            painter.setPen(pen)
            painter.drawRoundedRect(card.adjusted(-2.5, -2.5, 2.5, 2.5), radius + 2, radius + 2)
        middle = card.center().x()
        if seat["current"]:
            # the mark of the seat whose turn it is: a point of gold over the middle of the card's top
            painter.setPen(Qt.NoPen)
            painter.setBrush(_colour("accent"))
            painter.drawPolygon([QPointF(middle, card.top() - 4), QPointF(middle + 5, card.top() + 1),
                                 QPointF(middle, card.top() + 6), QPointF(middle - 5, card.top() + 1)])
        if self._targeted:
            # the mark of a seat that is chosen: a ring over the middle of its portrait
            centre = QPointF(window.center().x(), window.center().y())
            painter.setBrush(QColor(148, 180, 203, 40))
            painter.setPen(QPen(_colour("target"), 2.4))
            painter.drawEllipse(centre, 17, 17)
            painter.setPen(Qt.NoPen)
            painter.setBrush(_colour("target"))
            painter.drawEllipse(centre, 3.5, 3.5)

        font = QFont(self.font())

        # the badges over the corners of the portrait: the kingdom at the left, the role at the right -- named when it
        # is known; else a mark of identity (a guess with its sign, or the player's own); else a question mark when the
        # mode hides it (the marks of identity: the module says)
        self._role_box = QRect()
        badge = spec.badge
        badge_font = QFont(font)
        badge_font.setPixelSize(spec.badge_px)
        badge_font.setBold(True)
        painter.setFont(badge_font)
        metrics = QFontMetrics(badge_font)
        name = hero["kingdom_name"]
        box = QRectF(window.left() + 2, window.top() + 2, metrics.horizontalAdvance(name) + 10, badge)
        fill = QColor(hero["colour"])
        fill.setAlpha(235)
        painter.setPen(Qt.NoPen)
        painter.setBrush(fill)
        painter.drawRoundedRect(box, badge / 2, badge / 2)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(box, Qt.AlignCenter, name)
        mark = seat.get("mark") if self._marks else None
        label = self._role_label()
        if label is not None:
            role, look, listed, box = label
            self._role_box = box.toRect()
            words = QRectF(box.left(), box.top(), box.width() - (CARET if listed else 0), box.height())
            rim = _colour("muted")
            if look in (NAMED, AUTO):
                fill = QColor(seat["role_colour"] if look == NAMED else mark["colour"])
                fill.setAlpha(225 if look == NAMED else 190)
                pen = Qt.NoPen if look == NAMED else _dashed(QColor(255, 255, 255, 215))
                painter.setBrush(fill)
                painter.setPen(pen)
            else:
                # a mark by hand: the word in the colour of its role on the dark of the card; a hidden role nothing marks: none
                rim = QColor(mark["colour"]) if look == MANUAL else _colour("muted")
                painter.setPen(_dashed(rim))
                painter.setBrush(QColor(10, 30, 26, 200) if look == MANUAL else Qt.NoBrush)
            painter.drawRoundedRect(box, badge / 2, badge / 2)
            painter.setPen(QColor("#ffffff") if look in (NAMED, AUTO) else rim)
            painter.drawText(words, Qt.AlignCenter, role)
            if listed:
                # the caret: the label opens the picker
                tip, foot = box.center().y() + 1.5, box.center().y() - 2.5
                painter.setPen(Qt.NoPen)
                painter.setBrush(rim)
                painter.drawPolygon([QPointF(box.right() - CARET - 1, foot), QPointF(box.right() - 3, foot),
                                     QPointF((box.right() - CARET - 1 + box.right() - 3) / 2, tip)])

        # the name of the hero; in the colour of danger while the seat is dying
        named = self._font(font, pictures, spec.name, bold=True)
        metrics = QFontMetrics(named)
        painter.setFont(named)
        painter.setPen(_colour("danger") if seat["alive"] and seat["hp"] <= 0 else _colour("text"))
        hand_font = QFont(font)
        hand_font.setPixelSize(max(HAND_FONT, spec.dot))      # on a broad card it grows with its points of vigour
        hand_font.setBold(True)
        hand = str(seat["hand"])
        count = HAND_ICON[0] + HAND_GAP + QFontMetrics(hand_font).horizontalAdvance(hand) + 2
        row = rows["name"]
        painter.drawText(row, Qt.AlignLeft | Qt.AlignVCenter,
                         metrics.elidedText(hero["name"], Qt.ElideRight, max(0, int(row.width() - count - 4))))

        # the vigour: a dot for every point the seat has at most, the first ones filled and the rest hollow, and x/y
        # only once there are more than ``POINTS`` (no seat has more: the most is five)
        points = max(0, seat["max_hp"])
        row = rows["vigour"]
        if points > POINTS:
            tally = QFont(font)
            tally.setPixelSize(13)
            tally.setBold(True)
            painter.setFont(tally)
            painter.setPen(_colour("danger") if seat["hp"] <= 0 else _colour("success"))
            painter.drawText(QRectF(row.left(), row.top(), 46, row.height()), Qt.AlignLeft | Qt.AlignVCenter,
                             f"{seat['hp']}/{points}")
        elif seat["alive"]:
            for index, centre in enumerate(dot_centres(spec, points)):
                if index < max(seat["hp"], 0):
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(_colour("success"))
                    painter.drawEllipse(centre, spec.dot / 2, spec.dot / 2)
                    painter.setBrush(QColor(255, 255, 255, 110))
                    painter.drawEllipse(QPointF(centre.x() - spec.dot * 0.16, centre.y() - spec.dot * 0.2),
                                        spec.dot * 0.16, spec.dot * 0.13)
                else:
                    painter.setPen(QPen(QColor(EMPTY_EDGE), 1.2))
                    painter.setBrush(QColor(EMPTY_DOT))
                    painter.drawEllipse(centre, spec.dot / 2 - 0.6, spec.dot / 2 - 0.6)

        # the armour (the draft's 护甲): a square pip for every point, right of the row of vigour, in steel
        armour = seat.get("armour", 0)
        if seat["alive"] and armour:
            side = spec.dot * 0.58
            for centre in armour_centres(spec, points, armour):
                painter.setPen(QPen(_colour("muted"), 1))
                painter.setBrush(QColor(122, 158, 190))
                painter.drawRect(QRectF(centre.x() - side / 2, centre.y() - side / 2, side, side))

        # how many cards the seat holds: the shape of a card and the number, at the right of the row of vigour
        painter.setPen(Qt.NoPen)
        behind = _colour("muted")                      # the shape of a hand: two cards, one behind the other
        behind.setAlpha(120)
        painter.setBrush(behind)
        painter.drawRoundedRect(QRectF(row.right() - count + 4, row.center().y() - HAND_ICON[1] / 2 - 1, 8, HAND_ICON[1]), 2, 2)
        painter.setBrush(_colour("muted"))
        painter.drawRoundedRect(QRectF(row.right() - count + 2, row.center().y() - HAND_ICON[1] / 2, 8, HAND_ICON[1]), 2, 2)
        painter.setFont(hand_font)
        painter.setPen(_colour("text"))
        painter.drawText(QRectF(row.right() - count + 2 + HAND_ICON[0] + HAND_GAP, row.top(), count, row.height()),
                         Qt.AlignLeft | Qt.AlignVCenter, hand)

        # what the seat has equipped: a chip for each card that is there, nothing where none is.  The sign of its suit
        # in the colour of the suit as a dark panel shows it, its rank, and on the standard card its name too; a card
        # marked 切裂 (利刃) has its name struck out.  (The tool tip of a chip says the word of the slot.)  A slot that
        # holds nothing has the word of the slot in grey, no chip and no line, on the standard card alone -- the compact
        # one has not the room (2026-12-12).  On the standard card the sign, the rank and the gaps are as narrow as they
        # read, for the chip is 62 wide and the name of four letters -- four of the equipment cards -- has need of all
        # that is left (``equip_font``, ``equip_chip``; until 2026-12-12 it came out as 诸葛…)
        named = spec.equip_named
        for cell, slot in zip(equip_cells(spec), seat["slots"]):
            card_here = slot["card"]
            if card_here is None:
                if named:
                    ghost = QFont(font)
                    ghost.setPixelSize(GHOST_FONT)
                    painter.setFont(ghost)
                    painter.setPen(_colour("disabled"))
                    painter.drawText(cell, Qt.AlignCenter, slot["name"])
                continue
            chip = equip_chip(cell, spec)
            painter.setPen(QPen(QColor(255, 255, 255, 22), 1))
            painter.setBrush(QColor(*CHIP_FILL))
            painter.drawRoundedRect(chip, 4, 4)
            x = chip.left() + (CHIP_LEAD if named else 3)
            middle = chip.center().y()
            draw_suit(painter, card_here.get("suit"), x, middle - GLYPH / 2, GLYPH,
                      _colour("red_suit_lit" if card_here.get("red") else "text"))
            x += GLYPH + (0.5 if named else 1.5)
            small = QFont(font)
            small.setPixelSize(EQUIP_RANK_FONT if named else BARE_RANK_FONT)
            small.setBold(True)
            metrics = QFontMetrics(small)
            painter.setFont(small)
            painter.setPen(_colour("text"))
            rank = str(card_here.get("rank") or "")
            if rank:
                painter.drawText(QRectF(x, chip.top(), metrics.horizontalAdvance(rank) + 2, chip.height()),
                                 Qt.AlignLeft | Qt.AlignVCenter, rank)
                x += metrics.horizontalAdvance(rank) + (1 if named else 2.5)
            if named:
                words = QFont(font)
                words.setPixelSize(equip_font(card_here["name"]))
                metrics = QFontMetrics(words)
                painter.setFont(words)
                cut = seat["cut"] is not None and seat["cut"]["id"] == card_here["id"]
                painter.setPen(_colour("disabled") if cut else _colour("text"))
                room = chip.right() - x - 0.5
                painter.drawText(QRectF(x, chip.top(), room, chip.height()), Qt.AlignLeft | Qt.AlignVCenter,
                                 metrics.elidedText(card_here["name"], Qt.ElideRight, max(0, int(room))))
                if cut:
                    painter.setPen(QPen(_colour("danger"), 1))
                    painter.drawLine(QPointF(x, middle), QPointF(x + min(metrics.horizontalAdvance(card_here["name"]), room), middle))

        # over the foot of the portrait: a tile for every card in the judgement area, then the marks -- chips from the
        # left as many as fit (``marks_of``)
        row = QRectF(window.left() + 3, window.bottom() - spec.chip - 3, window.width() - 6, spec.chip)
        x = row.left()
        if not self._bubble:
            painter.setFont(font)
            for letter in judge_letters(seat):
                tile = QRectF(x, row.center().y() - spec.judge / 2, spec.judge, spec.judge)
                painter.setPen(QPen(QColor(JUDGE_COLOUR), 1))
                painter.setBrush(QColor(*CHIP_FILL))
                painter.drawRoundedRect(tile, 3, 3)
                small = QFont(font)
                small.setPixelSize(spec.judge - 3)
                painter.setFont(small)
                painter.setPen(_colour("text"))
                painter.drawText(tile, Qt.AlignCenter, letter)
                x += spec.judge + MARK_GAP
            if seat.get("chips"):
                small = QFont(font)
                small.setPixelSize(spec.chip_px)
                small.setBold(True)
                metrics = QFontMetrics(small)
                painter.setFont(small)
                for kind, word in marks_of(seat, row.right() - x):
                    breadth = metrics.horizontalAdvance(word) + MARK_PAD
                    fill = _colour("muted" if kind == "more" else MARK_COLOURS.get(kind, "muted"))
                    fill.setAlpha(235 if kind != "more" else 150)
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(fill)
                    painter.drawRoundedRect(QRectF(x, row.top(), breadth, row.height()), row.height() / 2, row.height() / 2)
                    painter.setPen(QColor("#ffffff"))
                    painter.drawText(QRectF(x, row.top(), breadth, row.height()), Qt.AlignCenter, word)
                    x += breadth + MARK_GAP

        # a seat that has fallen: 阵亡 over its portrait
        if not seat["alive"]:
            gone = self._font(font, pictures, 20 if spec.equip_named else 15, bold=True)
            metrics = QFontMetrics(gone)
            box = QRectF(window.center().x() - metrics.horizontalAdvance("阵亡") / 2 - 8, window.center().y() - 13,
                         metrics.horizontalAdvance("阵亡") + 16, 26)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(8, 26, 22, 200))
            painter.drawRoundedRect(box, 6, 6)
            painter.setFont(gone)
            painter.setPen(_colour("danger"))
            painter.drawText(box, Qt.AlignCenter, "阵亡")

        # when the seat loses vigour, what the rules said of it stands for a moment on a dark band over the portrait
        if self._bubble:
            said = QFont(font)
            said.setPixelSize(12)
            said.setBold(True)
            metrics = QFontMetrics(said)
            band = QRectF(window.left() + 2, window.center().y(), window.width() - 4, window.height() / 2 - 2)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(*BAND_FILL))
            painter.drawRoundedRect(band, 6, 6)
            painter.setFont(said)
            painter.setPen(_colour("danger"))
            painter.drawText(band.adjusted(6, 0, -6, 0), Qt.AlignCenter,
                             metrics.elidedText(self._bubble, Qt.ElideRight, max(0, int(band.width()) - 12)))
        self._paint_drop(painter, card, window, radius)

    def _paint_drop(self, painter: QPainter, card: QRectF, window: QRectF, radius: float) -> None:
        """The card of the hand is dragged (``set_drop``): the seat it is over and can be let go on is lit round its card, in the colour of
        what can be chosen and with a fainter light round that; the seat it is over and cannot be let go on is washed in light red and
        wears the sign that says no -- a ring with a bar from its top left to its bottom right -- over the middle of its portrait."""
        if self._drop not in (DROP_OVER, DROP_NO):
            return
        painter.setOpacity(1.0)
        lit = card.adjusted(-1.5, -1.5, 1.5, 1.5)
        if self._drop == DROP_OVER:
            light = _colour("target")
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(light.red(), light.green(), light.blue(), 70), 7.0))
            painter.drawRoundedRect(lit, radius + 1, radius + 1)
            painter.setPen(QPen(light, 2.6))
            painter.drawRoundedRect(lit, radius + 1, radius + 1)
            return
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(*DROP_WASH))
        painter.drawRoundedRect(card, radius, radius)
        centre, side = window.center(), min(window.width(), window.height()) * DROP_SIGN / 2
        painter.setBrush(QColor(8, 26, 22, 205))
        painter.drawEllipse(centre, side + 3, side + 3)            # the ground of the sign, that the ring reads over any portrait
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(_colour("danger"), max(2.0, side * 0.17)))
        painter.drawEllipse(centre, side, side)
        reach = side * 0.72
        painter.drawLine(QPointF(centre.x() - reach, centre.y() - reach), QPointF(centre.x() + reach, centre.y() + reach))

    @staticmethod
    def _font(base: QFont, pictures: "art.Art | None", pixels: int, bold: bool = False) -> QFont:
        return art.font(pictures, base, pixels, bold)

    @staticmethod
    def _portrait(seat: dict, pictures: "art.Art | None", window: QRectF) -> tuple[object, bool]:
        """The picture to draw in ``window`` for the hero of ``seat`` and whether it is one scaled to cover the window
        (the theme's portrait) rather than one standing whole in it (a sprite); (None, False) when there is none."""
        hero = seat["hero"]
        if pictures is None:
            return None, False
        if pictures.has(hero.get("art")):
            return pictures.scaled(hero["art"], window.size().toSize(), 1.0), True
        address = sprite_address(hero)
        if address is not None and pictures.has(address):
            return pictures.fitted(address, window.size().toSize(), 1.0), False
        return None, False

    # -- the mouse --------------------------------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._list_at(event.pos()):
            # the label that opens the picker: its click opens the marks and is not the click of the plate, be the plate one that can be
            # chosen or not
            self._role_pressed = True
            event.accept()
            return
        if self._targetable and event.button() == Qt.LeftButton:
            self._pressed = True
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        pressed, self._pressed = self._pressed, False
        on_role, self._role_pressed = self._role_pressed, False
        if on_role and self._seat is not None and self.rect().contains(event.pos()):
            self.role_clicked.emit(self._seat["id"])
            event.accept()
            return
        if pressed and self._seat is not None and self.rect().contains(event.pos()):
            self.clicked.emit(self._seat["id"])
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        """The cursor says what a click comes to: a hand on a label that opens the picker and on a plate that can be chosen."""
        hand = self._list_at(event.pos()) or self._targetable
        self.setCursor(Qt.PointingHandCursor if hand else Qt.ArrowCursor)

    def enterEvent(self, _event) -> None:
        self._under_mouse = True
        if self._targetable:
            self.update()

    def leaveEvent(self, _event) -> None:
        self._under_mouse = False
        if self._targetable:
            self.update()

    def event(self, event) -> bool:
        """What a card on the plate says when the mouse rests on that part of it: a chip of equipment, a card of the
        judgement area, a mark, or its vigour."""
        if event.type() == QEvent.ToolTip and self._seat is not None:
            words = self._tip_at(event.pos())
            if words:
                QToolTip.showText(event.globalPos(), words)
                return True
        return super().event(event)

    def _tip_at(self, position: QPoint) -> str:
        """What the card says when the mouse rests on ``position``: a slot that holds a card (the word of the slot,
        then the card), a card of the judgement area, or the seat's vigour.  A slot that holds nothing says
        nothing (the tool tip of the whole card says the rest)."""
        seat = self._seat
        spec = self._spec
        rows = self.rows()
        for cell, slot in zip(equip_cells(spec), seat["slots"]):
            if cell.translated(PAD, PAD).contains(position) and slot["card"]:
                return f"{slot['name']}：{card_words(slot['card'])}"
        window = rows["portrait"]
        x = window.left() + 3
        step = spec.judge + MARK_GAP
        top = window.bottom() - spec.chip - 3
        if top <= position.y() < top + spec.chip and position.x() >= x:
            letters = judge_letters(seat)
            index = (position.x() - x) // step
            if index < len(letters):
                return "判定区：" + card_words(seat["judge"][min(index, len(seat["judge"]) - 1)])
        if rows["vigour"].contains(position):
            if not seat["alive"]:
                return "已阵亡"
            return f"体力 {seat['hp']}/{seat['max_hp']}" + (f"　护甲 {seat['armour']}" if seat.get("armour") else "")
        return ""

    def sizeHint(self) -> QSize:
        return self.card_size()
