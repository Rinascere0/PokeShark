"""A card as the page draws it.

The first line of every card is its suit and its rank, side by side -- the sign of the suit in the colour of the
suit, the rank in black -- and under it the card's name, and the slot it goes into underneath.  A theme changes
the words; the shapes of the suits are the page's own.  A theme that has a picture for a card (``art`` in what it
says of the card: ``presenter.find_art``) has it on the whole face under the name, and a theme that has none -- as
the standard one has none for 杀 and for the equipment -- leaves the face as it is here.

Since 2026-12-20 the standard theme has a face for every card: the whole front of the card as one picture -- its
frame, its title and its illustration -- with two blanks the page fills (``face`` in what it says of the card:
``presenter.FACES``, made by ``tools/make_faces.py``).  A face is drawn as it is, cut by its own round, and the page
writes nothing of its own on it but what goes in the blanks: the sign of the suit and the rank in the pill at the top
left (``_place_face``), and in the seal at the bottom right of a weapon or a mount the number it is played with.  The
card's name is the title of the picture; where the next card of the hand covers that title, the name is written under
the pill, as it is on a card without a face.  What is written over a picture takes a rim (``FACE_RIM``): the fill of
a pill is any of the colours of the pack, and a stroke of ink alone would be lost on some.  A picture that is not a
face (a theme that has not said where its blanks are) is the picture in the middle of a card, in a window of the
page's own card, as every picture was until that day.  The key 简易 of the page draws every card as if the theme had
no picture at all: words alone, the card of this file's first page (``Art.simple``, ui/art.py, 2026-12-29).

On paper nothing is written nearer to the edge of a card than ``SAFE`` (``place`` says where everything goes, and a
test holds it to that): the name is made smaller to fit, and where it would be too small to read it goes on two lines.
On a face what goes in the pill keeps ``FACE_SIDE`` from the fill of the pill, and the name under the pill begins at
the left edge of the pill -- inside the frame the picture draws.

In the hand the cards stand side by side, whole, as long as there is the room; a hand too long for it is overlapped,
each card under the next, and what shows of a card is told to it (``reveal``, ``hand.HandView``): where enough of
it shows its face is as a whole one's, only its name standing at the left of what is seen; where little shows, it is
drawn ``strip`` -- on paper: words only, its suit and rank on the first line, its name under them, two letters on a
line, whatever picture the theme has for it; on a face: the picture as it is, with the sign of the suit in the pill
and the name under it.  (Until 2026-12-11 the hand was always overlapped: the user's UI review asked for whole cards
while they fit.)  A card nothing can be done with is greyed, never see-through, and its name stays readable.
"""

from __future__ import annotations

from dataclasses import dataclass

from PyQt5.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QApplication, QWidget

from pokeshark import presenter

from . import art, theme

HAND = (104, 146)
"""A card of the hand -- and of the stage, where an action shows its cards: one size for both."""
SIZES = {"hand": HAND, "small": (92, 129), "mini": (52, 74), "mid": (84, 118), "stage": HAND, "wide": (128, 180)}
"""The name of a size and its width and height (``stage`` is ``hand`` under the name the stage asks for; ``small`` and
``mid`` are what a card of the hand is drawn at where the hand would not fit whole at the full size, ``hand.HandView``)."""
WHOLE_NAME = 11
"""The least a letter of a name is drawn at when the name goes on one line on a card of the hand that the next one
lies over (in the pixels of a card of the hand); under it the name has two letters on a line."""
SAFE = 8
"""Nothing is written nearer than this to the edge of a card (the line of the frame inside it ends at 4.5)."""
GLYPH = 11.5
"""The side of the sign of the suit on the first line."""
RANK = 13
"""The pixel size of the rank on the first line, at the size of a card of the hand."""
GAP = 2
"""Between the sign of the suit and the rank."""
NAME = 16
"""The most a letter of a name is drawn at; a name is made smaller only to stay inside the card."""
LEAST = 14
"""The least a letter of a name is drawn at on one line of a card without a picture: under it the name has two lines."""
STRIP_NAME = 14
"""A letter of the name in the strip that shows of a card of the hand."""
ROW = 15
"""A line of the name in a strip."""
ART_TOP = 40
"""Where the picture of a card begins, in hundredths of the card's height: under the first line and the name."""
TAG = 9.5
"""The pixel size of the tag at the foot of a card (武器, 锦囊), and of the word that says where a card on loan lies."""
CHIP_LEAST = 8.0 / TAG
"""The least unit (a card's height over 110, what everything on a card is scaled by) the word of that chip is drawn at:
never under 8 px, on a mini card too."""
DIM = (8, 26, 22, 150)
DRAGGED_OPACITY = 0.4
"""How seen the card of the hand is while a copy of it is dragged to where it is used (``CardFace.set_dragging``, 2026-12-25): it
stands in its place half-seen, as a settlement that is done stands on the stage."""
"""The wash over a card nothing can be done with: the card stays paper, it is only greyed, and its name reads still
(the review of 2026-12-11 asked that)."""
HOVER = (255, 255, 255, 34)

# -- the face of a card: the picture that is the whole front of it (``_place_face``) ----------------------------------
FACE_GLYPH = 0.72
"""The side of the sign of the suit in the pill of a face, in hundredths of the height of the pill's fill."""
FACE_RANK = 1.1
"""The pixel size of the rank in the pill of a face at the most, in the same hundredths of the height of the pill's fill: a
tenth more than the pill is tall, so that a digit (about three quarters of its size) stands in it with a little air over it
and under it.  0.93 until 2026-12-20, when the user found the rank too small to read in the hand; 1.25 that day, as tall as
the pill; and 1.1 the same evening, the user's word on the preview -- 将目前所有牌面的数字小一号.  No larger than leaves
what the rank paints within the pill's height -- measured in the font it is written in, its tail under the line included (a
J and a Q hang one), which may stand ``FACE_TAIL`` out of the pill (``_place_face``; ``shark.js`` estimates it)."""
FACE_TAIL = 1.5
"""How far the tail of a J and of a Q may stand out of the pill of a face, over its height, in hundredths of the card's
height: any other rank stays within the pill to the pixel."""
TAILED = frozenset("JQ")
"""The ranks whose letter hangs a tail under the line."""
FACE_SIDE = 1.0
"""Between the fill of the pill and the first and the last stroke of what is written in it, in hundredths of the card's
height."""
FACE_GAP = 1.0
"""Between the sign of the suit and the rank in the pill of a face, in the same hundredths (``GAP`` is the room on paper)."""
FACE_RIM = 0.8
"""How wide the rim is round everything the page writes over the picture of a face, in hundredths of the card's height."""
FACE_NAME = 1.8
"""Between the pill of a face and the name written under it where the next card covers the title, in the same
hundredths."""
FACE_RANK_LEAST = 9
"""The least pixel size the rank in the pill of a face is written at while what is seen of the card has room for it:
the pill is a certain share of the card, and on a mini card that is under 7 pixels high."""
FACE_FLOOR = 6
"""The least pixel size the rank is ever written at: under that nothing is read.  The rank comes down to it for two
reasons -- a pill too short for the least that reads (a mini card's), and for want of room across."""

FACE_GLYPH_LEAST = 6.5
"""The least side of the sign of the suit there, in pixels, as ``FACE_RANK_LEAST``."""
SEAL = 1.25
"""The pixel size of what a seal says, in hundredths of the diameter of its disc."""
SEAL_LEAST = 8
"""The least pixel size a seal is written at; under it a seal is left as the picture has it (a mini card's)."""
SEAL_WIDE = 1.8
"""How much of the radius of a seal's disc what it says may take up, from side to side."""
SEAL_SIGN = 0.52
"""The side of the sign before what a seal says of a mount (+ or -), in hundredths of the size of the digit that follows
it: the sign is drawn (``draw_sign``), for the sign of a font is nearly as wide as a digit and +1 would be too small to read."""
SEAL_SIGN_GAP = 0.1
"""Between that sign and the digit, in the same hundredths."""
SEAL_BAR = 0.14
"""How thick the bars of that sign are, in hundredths of the size of the digit beside it (never under a pixel)."""


def suit_path(suit: str | None) -> QPainterPath:
    """The sign of a suit in a 12 by 12 box; an unknown suit is a small ring."""
    path = QPainterPath()
    if suit == "hearts":
        path.moveTo(6, 11.2)
        path.cubicTo(-2.6, 5.2, 0.5, 0, 6, 3.5)
        path.cubicTo(11.5, 0, 14.6, 5.2, 6, 11.2)
    elif suit == "spades":
        path.moveTo(6, 0.3)
        path.cubicTo(11.2, 5.4, 13.2, 8.7, 9.3, 8.7)
        path.lineTo(6.9, 8.2)
        path.lineTo(7.9, 11.7)
        path.lineTo(4.1, 11.7)
        path.lineTo(5.1, 8.2)
        path.lineTo(2.7, 8.7)
        path.cubicTo(-1.2, 8.7, 0.8, 5.4, 6, 0.3)
    elif suit == "diamonds":
        path.addPolygon(QPolygonF([QPointF(6, 0.4), QPointF(10.9, 6), QPointF(6, 11.6), QPointF(1.1, 6)]))
    elif suit == "clubs":
        path.addEllipse(QPointF(6, 3.1), 2.9, 2.9)
        path.addEllipse(QPointF(3.0, 7.5), 2.9, 2.9)
        path.addEllipse(QPointF(9.0, 7.5), 2.9, 2.9)
        path.addPolygon(QPolygonF([QPointF(4.6, 8), QPointF(7.4, 8), QPointF(8.5, 11.7), QPointF(3.5, 11.7)]))
    else:
        path.addEllipse(QPointF(6, 6), 3.6, 3.6)
    path.closeSubpath()
    return path


def draw_suit(painter: QPainter, suit: str | None, x: float, y: float, side: float, colour: QColor,
              rim: QColor | None = None, width: float = 0.0) -> None:
    """Draw the sign of ``suit`` with its top left corner at ``(x, y)``, ``side`` pixels wide; with a ``rim`` of that
    colour, ``width`` pixels wide, round it (the sign is drawn that much fatter in the rim first, then in its colour)."""
    painter.save()
    painter.translate(x, y)
    painter.scale(side / 12.0, side / 12.0)
    path = suit_path(suit)
    if rim is not None and width > 0:
        # the pen is scaled with the painter: its width is said in the 12 by 12 box of the sign
        painter.setPen(QPen(rim, width * 12.0 / side))
        painter.setBrush(QBrush(rim))
        painter.drawPath(path)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(colour))
    painter.drawPath(path)
    painter.restore()


def write(painter: QPainter, words: "Text", colour: QColor, rim: QColor | None = None, width: float = 0.0) -> None:
    """Write ``words`` in ``colour`` where they are laid out to go; with a ``rim`` of that colour, ``width`` pixels wide,
    round every stroke.  Qt writes a letter with the colour of its pen alone -- a brush fills a path, never a letter,
    and the width of the pen is not looked at --, so where a rim is asked for the letters are drawn as a path: stroked
    with a pen as wide as two rims first, then filled over it, which covers the half of the stroke that lies inside."""
    font = words.qfont()
    if rim is None or width <= 0:
        painter.setFont(font)
        painter.setPen(colour)
        painter.drawText(words.box, (Qt.AlignHCenter if words.centre else Qt.AlignLeft) | Qt.AlignVCenter, words.words)
        return
    metrics = QFontMetricsF(font)
    # where the pen is put down: as Qt puts it down for the box and its alignment (``ink_of`` reads the same)
    pen_at = QPointF(words.box.center().x() - metrics.horizontalAdvance(words.words) / 2 if words.centre else words.box.left(),
                     words.box.center().y() - metrics.height() / 2 + metrics.ascent())
    path = QPainterPath()
    path.addText(pen_at, font, words.words)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(rim, 2 * width))
    painter.strokePath(path, painter.pen())
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(colour))
    painter.drawPath(path)


def seal_spread(font: QFont, words: str, px: int) -> float:
    """How much room ``words`` take across a seal at ``px``, from the first stroke to the last: with a sign before the digits
    (a mount's +1 or -1) the sign is ``SEAL_SIGN`` and a ``SEAL_SIGN_GAP`` wide and the digits are measured by their strokes;
    digits alone are measured as ``spread`` does about the middle."""
    if words[:1] in ("+", "-"):
        return (SEAL_SIGN + SEAL_SIGN_GAP) * px + spread(font, words[1:], px)
    return spread(font, words, px, centre=True)


def draw_sign(painter: QPainter, sign: str, box: QRectF, colour: QColor, px: int) -> None:
    """A ``+`` or a ``-`` before what a seal says: a bar across ``box``, and for a plus one down it, each ``SEAL_BAR`` of the
    size of the digit (``px``) thick, never under a pixel -- on whole pixels, that the bars stay sharp."""
    bar = max(1, round(SEAL_BAR * px))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(colour))
    painter.drawRect(QRect(round(box.left()), round(box.center().y() - bar / 2), max(1, round(box.width())), bar))
    if sign == "+":
        painter.drawRect(QRect(round(box.center().x() - bar / 2), round(box.top()), bar, max(1, round(box.height()))))


def tooltip_of(card: dict | None) -> str:
    """What a card says when the mouse rests on it (``presenter.card_tip``: the web page writes the same)."""
    return presenter.card_tip(card)


@dataclass(frozen=True)
class Text:
    """Words drawn on a card: where, in what size and in what font.  The box is where nothing else is written; the
    words are aligned in it as ``centre`` says; over a picture they take a ``rim``."""
    words: str
    box: QRectF
    px: int
    font: QFont
    centre: bool = False
    rim: float = 0.0
    """How wide a rim the words take round their strokes: they stand over the picture of a card's face (``FACE_RIM``);
    0 for words on paper."""

    def qfont(self) -> QFont:
        """The font the words are drawn in."""
        made = QFont(self.font)
        made.setPixelSize(self.px)
        return made


def painted(font: QFont, words: str, px: int) -> QRectF:
    """What the glyphs of ``words`` cover at ``px`` in ``font``, counted from where the pen is put down (the left of
    the line and its baseline): tight around what is painted.  A font without a bold face is thickened by Qt, and its
    letters then reach past the width the font reports (as they do on the machine this was written on): this sees
    that, the advance does not."""
    probe = QFont(font)
    probe.setPixelSize(px)
    return QFontMetricsF(probe).tightBoundingRect(words)


def upright(box: QRectF, font: QFont, words: str, px: int) -> QRectF:
    """``box`` moved up or down by as much as makes the letters of ``words`` at ``px`` stand about its middle once the
    page sets them upright in it: Qt puts the middle of the line's height there, and in a font whose line has more
    room under its letters than over them they would stand high."""
    probe = QFont(font)
    probe.setPixelSize(px)
    metrics = QFontMetricsF(probe)
    ink = metrics.tightBoundingRect(words)
    # with the middle of the line at 0 the baseline is at ``ascent - height / 2``; the letters' middle is so far
    # above it
    return box.translated(0, -(metrics.ascent() - metrics.height() / 2 + (ink.top() + ink.bottom()) / 2))


def spread(font: QFont, words: str, px: int, centre: bool = False) -> float:
    """How much room ``words`` at ``px`` take from left to right: from where the pen is put down to the last of their
    strokes -- or, set about the middle of a box (the page centres them by the width the font reports), from the
    farther edge of the box to the farther stroke, doubled."""
    box = painted(font, words, px)
    if not centre:
        return box.right() - min(0.0, box.left())
    probe = QFont(font)
    probe.setPixelSize(px)
    half = QFontMetricsF(probe).horizontalAdvance(words) / 2
    return 2 * max(box.right() - half, half - box.left())


def fitted(font: QFont, words: str, most: int, room: float, least: int = 6, centre: bool = False) -> int:
    """The greatest pixel size up to ``most`` at which ``words`` take no more than ``room`` in ``font``, and never
    less than ``least``."""
    size = max(least, most)
    while size > least and spread(font, words, size, centre) > room + 0.01:
        size -= 1
    return size


def place(card: dict, size: str, reveal: float = 0.0, pictures: "art.Art | None" = None,
          font: QFont | None = None, at: tuple[int, int] | None = None, paper: bool | None = None) -> dict:
    """Where everything on the face of ``card`` goes, in the card's own pixels: ``glyph`` (the sign of the suit),
    ``rank``, ``name`` (its lines), ``tag``, ``chip`` (the tag's little plaque over a picture), ``window`` (the
    picture).  ``size`` is a name of ``SIZES``; ``reveal`` is how much of a strip that shows of a card of the hand is
    seen, 0 for a whole face; ``at`` is the width and height the card is drawn at where that is not its size's own (a
    face made another size: everything is laid out for the size it has).  Everything that is written covers no more
    than the box from ``safe[0]`` to ``safe[1]`` and from ``SAFE`` to as much from the other edges of the card -- in a
    strip, up to the card that lies over it -- whatever the font (the words are made smaller, or left out where they
    would be too small to read):  ``tests/test_shark_ui.py`` holds this for every card in every size.  Needs a
    ``QGuiApplication`` (it measures words).  ``paper`` says whether the card is drawn as paper whatever the
    theme has -- 简易 (``Art.simple``) is that; a face of reference (the codex's, PENDING 149) says False to keep
    its picture while the page draws 简易."""
    if paper is None:
        paper = bool(pictures is not None and pictures.simple)
    if paper:
        pictures = None                      # 简易: every card is paper, whatever the theme has (``Art.simple``)
    width, height = at if at is not None else SIZES[size]
    if reveal >= width:                      # as much of the card is seen as there is: a whole face
        reveal = 0.0
    unit = height / 110.0                    # every measure below is in hundredths of the card's height
    face = card.get("face") if pictures is not None and pictures.has(card.get("art")) else None
    if face:
        # the picture is the whole front of the card: everything the page writes goes in its blanks
        return _place_face(card, face, reveal, width, height, unit, font or QFont(), pictures)
    base = font or QFont()
    bold = QFont(base)
    bold.setBold(True)                       # the rank; the name on paper and in a strip
    left = SAFE * unit
    # the right edge of what may be written: ``SAFE`` from the card's edge, or in a strip the card that lies over it
    right = (reveal if reveal else width) - (2.5 * unit if reveal else SAFE * unit)
    room = right - left
    picture = pictures is not None and pictures.has(card.get("art"))
    lettering = art.font(pictures, base, max(6, round(NAME * unit)), bold=True) if picture else bold   # over a picture: the theme's font
    placed: dict = {"glyph": None, "rank": None, "name": [], "tag": None, "chip": None, "window": None, "face": None,
                    "seal": None, "safe": (left, right), "unit": unit, "seen": 0.0}
    # ``seen``: how much of a card of the hand the next one leaves seen, when that is enough for its name on one line
    rank_words = str(card.get("rank") or "")
    side, px = GLYPH * unit, max(6, round(RANK * unit))
    wide = spread(bold, rank_words, px) if rank_words else 0.0
    # a strip that shows little of a card: the first line is made smaller until it fits, and what would be too small
    # to read is left out -- the rank first, then the sign of the suit
    least_rank, least_side = max(5, round(7 * unit)), 6 * unit
    while card.get("suit") and rank_words and side + GAP * unit + wide > room + 0.01 and (px > least_rank or side > least_side):
        if px > least_rank:
            px -= 1
            wide = spread(bold, rank_words, px)
        else:
            side = max(least_side, side - 0.5 * unit)
    if card.get("suit") and rank_words and side + GAP * unit + wide > room + 0.01:
        rank_words, wide = "", 0.0
    if card.get("suit") and side > room:
        side = 0.0
    # the first line is as tall as the taller of the two, and both stand about its middle (a Q reaches under the line)
    band = max(side, painted(bold, rank_words, px).height() if rank_words else 0.0)
    if side:
        placed["glyph"] = QRectF(left, left + (band - side) / 2, side, side)
    first = left + band if (side or rank_words) else left     # the bottom of what the first line covers; nothing: the edge
    if rank_words:
        # a letter whose strokes reach to the left of where the pen is put down (a J in some fonts) starts with them
        # a ``GAP`` after the sign, not with its line
        over = min(0.0, painted(bold, rank_words, px).left())
        x = left + ((side + GAP * unit) if side else 0) - over
        middle = left + band / 2
        placed["rank"] = Text(rank_words, upright(QRectF(x, middle - 10 * unit, right - x, 20 * unit), bold, rank_words, px),
                              px, bold)
    name = card.get("name") or ""
    count = max(len(name), 1)
    if reveal:
        # a card of the hand the next one lies over.  Where enough of it shows, its name goes on one line at the left
        # of what is seen (under the suit and the rank, as large as that room allows: ``WHOLE_NAME`` at the least),
        # with the picture of the theme under it where it has one -- the next card covers the rest; where little
        # shows, it is the strip: two letters of the name on a line (a name of five letters has three lines); one
        # letter on a line only where two would be too small to read; nothing where even that would be (the tool tip
        # has the name)
        most, per = max(6, round(STRIP_NAME * unit)), 2
        one = fitted(lettering, name, max(6, round(NAME * unit)), room) if name else 0
        if one >= round(WHOLE_NAME * unit):
            # a letter whose strokes reach to the left of where the pen is put down (Qt's bold for a font without a bold
            # face) starts with them inside the box, as the rank does
            over = min(0.0, painted(lettering, name, one).left())
            box = QRectF(left - over, first + 2 * unit, room + over, 17 * unit)
            placed["name"].append(Text(name, upright(box, lettering, name, one), one, lettering))
            if picture:
                top = max(ART_TOP * unit, ink_of(placed["name"][0]).bottom() + unit)
                placed["window"] = QRectF(5 * unit, top, width - 10 * unit, height - top - 5 * unit)
            placed["seen"] = reveal
            return placed
        lettering = bold          # the strip is written in the page's own font, as it always was
        rows = [name[start:start + per] for start in range(0, len(name), per)]      # every line as large as the widest allows
        px = min(fitted(lettering, line, most, room) for line in rows)
        if px < round(10 * unit):
            per = 1
            rows = [name[start:start + per] for start in range(0, min(len(name), 2), per)]
            px = min(fitted(lettering, line, most, room) for line in rows)
        if px < round(8 * unit):
            px = 0                                   # too narrow for the name: the tool tip has it
        top = first + 3.5 * unit
        for line in rows if px else []:
            step = max(ROW * unit, painted(lettering, line, px).height() + unit)      # a line is never on the one above
            over = min(0.0, painted(lettering, line, px).left())                     # as above: the strokes start inside the box
            placed["name"].append(Text(line, upright(QRectF(left - over, top, room + over, step), lettering, line, px), px,
                                       lettering))
            top += step
    elif picture:
        # the whole face with a picture: the name on one line under the suit and the rank, as large as it fits; the
        # picture begins under the name -- where a taller line of the first line (or of the name) leaves room
        px = fitted(lettering, name, max(6, round(NAME * unit)), room, centre=True)
        box = QRectF(left, first + 2 * unit, room, 17 * unit)
        placed["name"].append(Text(name, upright(box, lettering, name, px), px, lettering, centre=True))
        under = ink_of(placed["name"][0]).bottom() + unit
        top = max(ART_TOP * unit, under)
        placed["window"] = QRectF(5 * unit, top, width - 10 * unit, height - top - 5 * unit)
    else:
        # the whole face without one: the name across the middle of the card, on two lines where one would be too small
        most = max(6, round(NAME * unit))
        one = fitted(lettering, name, most, room, centre=True)
        first = count // 2                     # 青龙偃月刀 is 青龙 / 偃月刀: the shorter half comes first
        lines = [name] if one >= round(LEAST * unit) else [name[:first], name[first:]]
        px = min(fitted(lettering, line, most, room, centre=True) for line in lines)
        step = px + 2 * unit
        top = 42 * unit + (48 * unit - step * len(lines)) / 2
        for line in lines:
            placed["name"].append(Text(line, upright(QRectF(left, top, room, step), lettering, line, px), px, lettering,
                                        centre=True))
            top += step
    if card.get("tag") and unit >= 0.8 and not reveal:      # a strip has no room for the tag
        words, plain = card["tag"], QFont(base)
        if picture:
            # over the corner of the picture, on a small chip of the card's own paper
            px = max(6, round(TAG * unit))
            side = min(room, max(25 * unit, spread(plain, words, px) + 8 * unit))
            placed["chip"] = QRectF(left, height - 22 * unit, side, 13 * unit)
            placed["tag"] = Text(words, upright(placed["chip"].adjusted(4 * unit, 0, -4 * unit, 0), plain, words, px), px,
                                 plain, centre=True)
        else:
            px = fitted(plain, words, max(6, round(TAG * unit)), room, centre=True)
            placed["tag"] = Text(words, upright(QRectF(left, height - 22 * unit, room, 14 * unit), plain, words, px), px,
                                 plain, centre=True)
    return placed


def _place_face(card: dict, face: dict, reveal: float, width: int, height: int, unit: float, base: QFont,
                pictures: "art.Art") -> dict:
    """Where everything the page writes goes on a card whose picture is the whole front of it (``place``; ``face`` is
    what the model says of its blanks, ``presenter._faces``): ``face``, the rectangle the picture covers, and ``round``,
    the radius of its own corner; ``corner``, the pill at the top left; ``glyph`` and ``rank``, the sign of the suit and
    the rank inside the pill -- about its middle where the whole card is seen, kept clear of the card that lies over
    this one where it is not, the rank made smaller and at last left out where the room is short; ``seal``, what the
    seal at the bottom right says (``card["seal"]``), on a card that is seen whole and large enough to say it; ``name``,
    lines under the pill where the next card covers the title of the picture.  What is written over the picture takes a
    rim (``Text.rim``).  The rest -- ``tag``, ``chip`` and ``window`` -- a face has not: the picture says what the card
    is.  ``safe`` is where the name may be written, from the left edge of the pill to the edge of what is seen.
    Needs a ``QGuiApplication``."""
    (x0, y0, x1, y1), round_ = face["corner"], face["round"] * width
    corner = QRectF(x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height)
    right = (reveal if reveal else width) - (2.5 * unit if reveal else SAFE * unit)
    bold = QFont(base)
    bold.setBold(True)                       # the rank, as on any card
    placed: dict = {"glyph": None, "rank": None, "name": [], "tag": None, "chip": None, "window": None, "seal": None,
                    "face": QRectF(0, 0, width, height), "round": round_, "corner": corner,
                    "safe": (corner.left(), right), "unit": unit, "seen": 0.0}
    # -- the sign of the suit and the rank in the pill: about its middle where the whole card is seen, and no further
    # than the card that lies over this one where it is not.  Where the room is short the rank is made smaller, down to
    # ``FACE_LEAST``; under that the two stand from the left of the pill and the rank runs on over the picture past
    # the pill (with its rim) on a card small enough for that to happen, a mini card's -- the pill of the pack is a
    # certain share of the card, and smaller than 9 pixels a number is not read.  What does not fit what is seen of
    # the card is left out, the rank first, then the sign
    rank_words = str(card.get("rank") or "")
    pad = FACE_SIDE * unit
    room = max(0.0, corner.width() - 2 * pad)                     # inside the pill
    edge = max(0.0, right - corner.left() - pad)                  # what is seen of the card, past the pill's left side
    side = max(FACE_GLYPH_LEAST, FACE_GLYPH * corner.height())
    least = max(FACE_FLOOR, min(FACE_RANK_LEAST, round(FACE_RANK * corner.height())))
    rim = FACE_RIM * unit
    # as large as the pill has it by its height -- the index fills the blank --, but no larger than leaves what the rank
    # paints within the pill's height, its tail under the line included (a J and a Q hang one), which may stand ``FACE_TAIL``
    # out of it.  What it paints is measured in the font it is written in: a digit is about three quarters of its size tall
    # there, a J and a Q a fifth more
    most = round(FACE_RANK * corner.height())
    tail = FACE_TAIL * unit if set(rank_words) & TAILED else 0.0
    px = max(least, most)
    while rank_words and px > FACE_FLOOR and painted(bold, rank_words, px).height() > corner.height() + tail:
        px -= 1                              # on a mini card's pill the least that reads is taller than the pill: the pill wins
    wide = spread(bold, rank_words, px) if rank_words else 0.0
    gap = FACE_GAP * unit
    while rank_words and side + gap + wide > min(room, edge) + 0.01 and px > least:
        px -= 1
        wide = spread(bold, rank_words, px)
    if rank_words and side + gap + wide > edge + 0.01:
        rank_words, wide = "", 0.0            # too narrow for both: the sign says the suit, the tool tip has the rest
    least_side = min(FACE_GLYPH_LEAST, FACE_GLYPH * corner.height())
    while card.get("suit") and side > edge + 0.01 and side > least_side:
        side = max(least_side, side - 0.25 * corner.height())
    if card.get("suit") and side > edge + 0.01:
        side = 0.0                            # too narrow for any: the picture alone
    if side:
        # about the middle of the room the pill leaves -- of what is seen of it, where the next card lies over part of the pill
        shown = side + (gap + wide if rank_words else 0.0)
        seen = min(room, edge)
        x = corner.left() + pad + (max(0.0, (seen - shown) / 2) if shown <= seen + 0.01 else 0.0)
        middle = corner.center().y()
        placed["glyph"] = QRectF(x, middle - side / 2, side, side)
        if rank_words:
            # a letter whose strokes reach to the left of where the pen is put down starts with them a ``GAP`` after the sign
            over = min(0.0, painted(bold, rank_words, px).left())
            x_rank = x + side + gap - over
            placed["rank"] = Text(rank_words, upright(QRectF(x_rank, middle - 10 * unit, max(0.0, right - x_rank), 20 * unit),
                                                      bold, rank_words, px), px, bold, rim=rim)
    # -- the name, where the next card covers the title of the picture: under the pill, from its left edge to the edge
    # of what is seen -- as on a card with a picture in a window
    name = card.get("name") or ""
    left = corner.left()
    room_name = right - left
    if reveal and name:
        lettering = art.font(pictures, base, max(6, round(NAME * unit)), bold=True)
        one = fitted(lettering, name, max(6, round(NAME * unit)), room_name)
        if one >= round(WHOLE_NAME * unit):
            # enough shows for the name on one line at the left of what is seen, in the font of the theme
            over = min(0.0, painted(lettering, name, one).left())
            box = QRectF(left - over, corner.bottom() + FACE_NAME * unit, room_name + over, 17 * unit)
            placed["name"].append(Text(name, upright(box, lettering, name, one), one, lettering, rim=rim))
            placed["seen"] = reveal
        else:
            # the strip: two letters of the name on a line, in the page's own font; one on a line only where two would
            # be too small to read; nothing where even that would be
            lettering = bold
            rows = [name[start:start + 2] for start in range(0, len(name), 2)]
            px = min(fitted(lettering, line, max(6, round(STRIP_NAME * unit)), room_name) for line in rows)
            if px < round(10 * unit):
                rows = [name[start:start + 1] for start in range(0, min(len(name), 2))]
                px = min(fitted(lettering, line, max(6, round(STRIP_NAME * unit)), room_name) for line in rows)
            if px < round(8 * unit):
                px = 0
            top = corner.bottom() + 2.5 * unit
            for line in rows if px else []:
                step = max(ROW * unit, painted(lettering, line, px).height() + unit)
                over = min(0.0, painted(lettering, line, px).left())
                placed["name"].append(Text(line, upright(QRectF(left - over, top, room_name + over, step), lettering, line, px),
                                           px, lettering, rim=rim))
                top += step
    # -- the seal: what the card is played with, on a card that is seen whole and large enough to say it.  Digits stand about
    # the middle of the disc; the + or the - before a mount's digit is drawn beside them (``draw_sign``), the two about the
    # middle together
    seal, words = face.get("seal"), str(card.get("seal") or "")
    if seal and words and not reveal:
        radius = seal[2] * width
        disc = QRectF(seal[0] * width - radius, seal[1] * height - radius, 2 * radius, 2 * radius)
        px = max(6, round(SEAL * disc.height()))
        while px > 6 and seal_spread(bold, words, px) > SEAL_WIDE * radius:
            px -= 1
        if px >= SEAL_LEAST:
            sign, digits = (words[0], words[1:]) if words[:1] in ("+", "-") else ("", words)
            if sign:
                wide, ink = seal_spread(bold, words, px), painted(bold, digits, px)
                left = disc.center().x() + wide / 2 - ink.right()           # the last stroke of the digits ends the whole
                placed["seal"] = Text(digits, upright(QRectF(left, disc.top(), max(0.0, disc.right() - left), disc.height()),
                                                      bold, digits, px), px, bold)
                side = SEAL_SIGN * px
                placed["seal_sign"] = (sign, QRectF(disc.center().x() - wide / 2, disc.center().y() - side / 2, side, side), px)
            else:
                placed["seal"] = Text(words, upright(disc, bold, words, px), px, bold, centre=True)
            placed["disc"] = disc
    return placed


class CardFace(QWidget):
    """The face of one card, or an empty slot.

    ``clicked`` carries the id of the card.  A card can be clicked only when ``set_clickable`` says so, and the
    cursor over it says the same.  ``set_state`` dims a card (nothing can be done with it now), marks it as the
    one chosen, or as one of the answers a prompt waits for.

    The mouse (2026-12-25, the user's word: 手牌使用拖动法使用): with the left button down on a card that can be clicked, the mouse going
    further than a drag begins (``QApplication.startDragDistance``) is told by ``dragged`` with the id of the card and where the mouse
    is, in the pixels of the screen, and the button coming up by ``dropped``; the page says whether the card is dragged to where it is
    used (``ui/page.py``, ``SharkPage._card_dragged``).  The button coming up on the card with no drag gone before it is a click.
    """

    clicked = pyqtSignal(str)
    dragged = pyqtSignal(str, QPoint)
    dropped = pyqtSignal(str, QPoint)

    def __init__(self, size: str = "hand", parent=None, strip: bool = False, reference: bool = False) -> None:
        super().__init__(parent)
        self._size = size
        self._strip = bool(strip)              # drawn for the strip that shows of a card of the hand (the module says)
        self._reference = bool(reference)      # a face of reference (the codex's): it keeps its picture while the page
                                               # draws 简易 -- the codex says what a card LOOKS like (PENDING 149)
        self._last = False                 # ... unless it is the last card of the hand, which shows its whole face
        self._reveal = 0.0                  # how much of it the next card leaves seen (``set_reveal``)
        self._card: dict | None = None
        self._slot = ""                   # the word written in an empty slot
        self._from = ""                     # where a card of mine on loan in the hand lies (``set_from``)
        self._clickable = self._dim = self._chosen = self._offered = False
        self._under_mouse = self._pressed = self._moved = self._dragging = False
        self._press_at = QPoint()                 # where the mouse went down, in the pixels of the screen
        width, height = SIZES[size]
        self.setFixedSize(width, height)

    # -- what is shown ----------------------------------------------------------------------------------------

    def sizeHint(self) -> QSize:
        return QSize(*SIZES[self._size])

    def size_name(self) -> str:
        """The size the card is drawn at (a name of ``SIZES``)."""
        return self._size

    def set_size(self, size: str) -> None:
        """Draw the card at the size ``size`` (a name of ``SIZES``)."""
        if size != self._size:
            self._size = size
            self.setFixedSize(*SIZES[size])
            self.update()

    def card(self) -> dict | None:
        return self._card

    def set_card(self, card: dict | None, slot: str = "") -> None:
        """Show ``card``; None shows an empty slot with the word ``slot`` in it."""
        self._card = card
        self._slot = slot
        self.setToolTip(tooltip_of(card))
        self.update()

    def set_from(self, word: str | None) -> None:
        """Say where the card lies that is not in the hand (a card the seat has equipped, one of its judgement area, one of
        its piles) while it stands in the row of the hand on loan: the word is written on a chip over the top right corner
        of the card.  Nothing where the card is in the hand."""
        word = word or ""
        if word != self._from:
            self._from = word
            self.update()

    def from_(self) -> str:
        """The word that says where the card lies on loan ("" for a card of the hand)."""
        return self._from

    def set_clickable(self, clickable: bool) -> None:
        self._clickable = clickable
        self.setCursor(Qt.PointingHandCursor if clickable else Qt.ArrowCursor)

    def clickable(self) -> bool:
        """Whether a click on the card is told (``clicked``) now."""
        return self._clickable

    def dim(self) -> bool:
        """Whether nothing can be done with the card now (it is greyed)."""
        return self._dim

    def set_dragging(self, dragging: bool) -> None:
        """A copy of the card is being dragged to where it is used: the card stands in its place half-seen meanwhile."""
        if bool(dragging) != self._dragging:
            self._dragging = bool(dragging)
            self.update()

    def dragging(self) -> bool:
        return self._dragging

    def set_last(self, last: bool) -> None:
        """Say whether the card is the last of the hand: one drawn ``strip`` shows its whole face then."""
        if self._last != bool(last):
            self._last = bool(last)
            self.update()

    def set_reveal(self, reveal: float) -> None:
        """Say how much of the strip is seen: the next card of the hand lies over the rest (``hand.HandView``)."""
        if self._reveal != reveal:
            self._reveal = reveal
            self.update()

    def set_state(self, *, dim: bool = False, chosen: bool = False, offered: bool = False) -> None:
        self._dim, self._chosen, self._offered = dim, chosen, offered
        self.update()

    def _art(self) -> Art | None:
        """The art of the page, or None while the page draws 简易 (``Art.simple``: every card is paper) -- a face of
        reference (the codex's, PENDING 149) keeps its picture whatever the switch says."""
        pictures = art.of(self)
        if pictures is not None and pictures.simple and not self._reference:
            return None
        return pictures

    def placed(self) -> dict | None:
        """Where everything on the card goes now (``place``); None for an empty slot."""
        if self._card is None:
            return None
        reveal = self._reveal if self._strip and not self._last else 0.0
        # laid out for the size the face has, which is not always that of its size's name (the stage and the piles make
        # their faces the size the room allows)
        return place(self._card, self._size, reveal, self._art(), self.font(), at=(self.width(), self.height()),
                     paper=False if self._reference else None)

    # -- painting ---------------------------------------------------------------------------------------------

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        if self._dragging:
            painter.setOpacity(DRAGGED_OPACITY)
        width, height = self.width(), self.height()
        unit = height / 110.0
        face = QRectF(1.2 * unit, 1.2 * unit, width - 2.4 * unit, height - 2.4 * unit)
        if self._card is None:
            self._paint_slot(painter, face, unit)
            return
        card = self._card
        pictures = self._art()
        placed = self.placed()
        tokens = theme.TOKENS
        if placed["face"] is None:
            if self._chosen or self._offered:
                # chosen: the colour of action; one of the answers a prompt waits for (selectable): blue -- the two are
                # told apart, as the review of 2026-12-11 asked
                edge = QColor(tokens["accent"] if self._chosen else tokens["target"])
                painter.setPen(QPen(edge, 2.6 * unit))
            else:
                painter.setPen(QPen(QColor(tokens["border"]), 1.2 * unit))
            painter.setBrush(QBrush(QColor(tokens["paper"])))
            painter.drawRoundedRect(face, 7 * unit, 7 * unit)
            painter.setPen(QPen(QColor(card.get("colour") or "#9a9a9a"), 1.1 * unit))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(face.adjusted(3.4 * unit, 3.4 * unit, -3.4 * unit, -3.4 * unit), 4.4 * unit, 4.4 * unit)
            over = False
            wash, round_ = face, 7 * unit
        else:
            # the picture is the whole front of the card: it is drawn as it is, and what the page writes takes a rim
            self._paint_face(painter, card, placed, pictures, unit)
            over = True
            wash, round_ = placed["face"], placed["round"]
        if placed["window"] is not None:
            picture = pictures.scaled(card.get("art"), placed["window"].size().toSize(), self.devicePixelRatioF())
            art.in_window(painter, picture, placed["window"], 4 * unit)
        # the sign of the suit in the colour of the suit; every number and every name in ink
        rim = QColor(tokens["face_rim"]) if over else None
        width = FACE_RIM * unit
        if placed["glyph"] is not None:
            red = bool(card.get("red"))
            colour = QColor(tokens["face_red"] if over and red else tokens["red_suit"] if red
                            else tokens["face_ink"] if over else tokens["black_suit"])
            draw_suit(painter, card.get("suit"), placed["glyph"].x(), placed["glyph"].y(), placed["glyph"].width(),
                      colour, rim, width if over else 0.0)
        ink = QColor(tokens["face_ink"] if over else tokens["ink"])
        for words in (placed["rank"], *placed["name"], placed["seal"]):
            if words is not None:
                write(painter, words, ink, rim if words.rim else None, words.rim)
        if placed.get("seal_sign") is not None:
            draw_sign(painter, placed["seal_sign"][0], placed["seal_sign"][1], ink, placed["seal_sign"][2])
        if placed["tag"] is not None:
            painter.setFont(placed["tag"].qfont())
            if placed["chip"] is not None:
                # over the corner of the picture, on a small chip of the card's own paper
                painter.setPen(Qt.NoPen)
                painter.setBrush(QBrush(QColor(245, 238, 220, 225)))
                painter.drawRoundedRect(placed["chip"], 3 * unit, 3 * unit)
            painter.setPen(QColor("#6d717c"))
            painter.drawText(placed["tag"].box, Qt.AlignHCenter | Qt.AlignVCenter, placed["tag"].words)
        self._paint_from(painter, unit)
        if self._dim:
            # nothing can be done with the card: greyed, but paper still (never see-through)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(*DIM)))
            painter.drawRoundedRect(wash, round_, round_)
        if self._under_mouse and self._clickable and not self._dim:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(*HOVER))
            painter.drawRoundedRect(wash, round_, round_)
            if not self._chosen:
                painter.setBrush(Qt.NoBrush)
                painter.setPen(QPen(QColor(tokens["target"]), 1.6 * unit))
                painter.drawRoundedRect(wash.adjusted(0.8 * unit, 0.8 * unit, -0.8 * unit, -0.8 * unit),
                                        max(0.0, round_ - 0.8 * unit), max(0.0, round_ - 0.8 * unit))

    def _paint_face(self, painter: QPainter, card: dict, placed: dict, pictures: "art.Art", unit: float) -> None:
        """The picture of the card's face over the whole card, cut by its own round (``_place_face``); where the picture
        cannot be read after all, the card is paper as any other.  A card that is chosen, or one of the answers a prompt
        waits for, has the edge of that drawn inside the picture's own frame."""
        picture = pictures.stretched(card["art"], placed["face"].size().toSize(), self.devicePixelRatioF())
        if picture is not None:
            clip = QPainterPath()
            clip.addRoundedRect(placed["face"], placed["round"], placed["round"])
            painter.save()
            painter.setClipPath(clip)
            painter.drawPixmap(QPointF(0, 0), picture)
            painter.restore()
        else:
            painter.setPen(QPen(QColor(theme.TOKENS["border"]), 1.2 * unit))
            painter.setBrush(QBrush(QColor(theme.TOKENS["paper"])))
            painter.drawRoundedRect(placed["face"].adjusted(1.2 * unit, 1.2 * unit, -1.2 * unit, -1.2 * unit), 7 * unit, 7 * unit)
        if self._chosen or self._offered:
            edge = QColor(theme.TOKENS["accent"] if self._chosen else theme.TOKENS["target"])
            pen = 2.6 * unit
            whole = placed["face"]
            painter.setPen(QPen(edge, pen))
            painter.setBrush(Qt.NoBrush)
            inner = max(0.0, placed["round"] - pen / 2)
            painter.drawRoundedRect(QRectF(pen / 2, pen / 2, whole.width() - pen, whole.height() - pen), inner, inner)

    def has_face(self) -> bool:
        """Whether the card shown is drawn with the picture that is the whole front of it (``presenter.FACES``).
        Not while the page draws it 简易 (``Art.simple``): the card is paper, and the chip that says where a card on
        loan lies stands at the top right, as on any paper card."""
        pictures = self._art()
        return bool(self._card and self._card.get("face") and pictures is not None and pictures.has(self._card.get("art")))

    def from_box(self) -> QRectF | None:
        """The chip over the top right corner of the card that says where it lies on loan, in the card's own pixels; None
        for a card of the hand or an empty slot.  It stands as far from the edges of the card as everything written on it
        (``SAFE``) and is no taller than the first line of the card (the sign of its suit and its rank).  On a card whose
        picture is the whole front of it the chip stands over the bottom left corner instead: the top right is where the
        picture has the card's title."""
        if not self._card or not self._from or (self._strip and not self._last):
            return None
        unit, word = self.height() / 110.0, max(self.height() / 110.0, CHIP_LEAST)
        plain = QFont(self.font())
        plain.setPixelSize(max(6, round(TAG * word)))
        side = max(25 * word, spread(plain, self._from, max(6, round(TAG * word))) + 8 * word)
        if self.has_face():
            return QRectF(SAFE * unit, self.height() - SAFE * unit - 12 * word, side, 12 * word)
        right = self.width() - SAFE * unit
        return QRectF(right - side, SAFE * unit, side, 12 * word)

    def _paint_from(self, painter: QPainter, unit: float) -> None:
        """The word that says where a card on loan lies, on a chip of the card's own paper over its top right corner."""
        box = self.from_box()
        if box is None:
            return
        words = QFont(self.font())
        unit = max(self.height() / 110.0, CHIP_LEAST)     # the word is never under 8 px, whatever the size of the card
        px = max(6, round(TAG * unit))
        words.setPixelSize(px)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(245, 238, 220, 225)))
        painter.drawRoundedRect(box, 3 * unit, 3 * unit)
        text = Text(self._from, upright(box.adjusted(4 * unit, 0, -4 * unit, 0), words, self._from, px), px, words, centre=True)
        painter.setFont(text.qfont())
        painter.setPen(QColor("#6d717c"))
        painter.drawText(text.box, Qt.AlignHCenter | Qt.AlignVCenter, text.words)

    def _paint_slot(self, painter: QPainter, face: QRectF, unit: float) -> None:
        pen = QPen(QColor(theme.TOKENS["border"]), 1.2 * unit)
        pen.setStyle(Qt.DotLine)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor(255, 255, 255, 10)))
        painter.drawRoundedRect(face, 7 * unit, 7 * unit)
        if self._slot:
            word = QFont(self.font())
            word.setPixelSize(max(6, round(TAG * unit)))
            painter.setFont(word)
            painter.setPen(QColor(theme.TOKENS["muted"]))
            painter.drawText(face.adjusted(4 * unit, 4 * unit, -4 * unit, -4 * unit), Qt.AlignCenter, self._slot)

    # -- the mouse --------------------------------------------------------------------------------------------

    def mousePressEvent(self, event) -> None:
        if self._clickable and event.button() == Qt.LeftButton:
            self._pressed, self._moved, self._press_at = True, False, event.globalPos()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        """With the left button down on the card (Qt keeps the mouse with the widget the press came to): the mouse gone further
        than a drag begins, where it is told to the page, move after move."""
        if not self._pressed or self._card is None:
            return super().mouseMoveEvent(event)
        if not self._moved and (event.globalPos() - self._press_at).manhattanLength() >= QApplication.startDragDistance():
            self._moved = True
        if self._moved:
            self.dragged.emit(self._card["id"], event.globalPos())
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        pressed, self._pressed = self._pressed, False
        if not pressed or self._card is None:
            return
        moved, self._moved = self._moved, False
        if moved:
            self.dragged.emit(self._card["id"], event.globalPos())     # the last place it was seen: the page judges the drop there
            self.dropped.emit(self._card["id"], event.globalPos())
        elif self.rect().contains(event.pos()):
            self.clicked.emit(self._card["id"])
        event.accept()

    def enterEvent(self, _event) -> None:
        self._under_mouse = True
        self.update()

    def leaveEvent(self, _event) -> None:
        self._under_mouse = False
        self.update()


def ink_of(words: Text) -> QRectF:
    """The rectangle the letters of ``words`` actually cover once they are drawn as the page draws them (their line
    set upright in ``words.box``, at the left or about the middle of it, in their own font, with their rim where they
    take one): tight around what is painted.  ``tests/test_shark_ui.py`` holds it inside the card."""
    metrics = QFontMetricsF(words.qfont())
    baseline = words.box.center().y() - metrics.height() / 2 + metrics.ascent()
    x = words.box.center().x() - metrics.horizontalAdvance(words.words) / 2 if words.centre else words.box.left()
    # what the glyphs cover, tight (``boundingRect`` of a string would be a line's height, not the letters')
    return metrics.tightBoundingRect(words.words).translated(x, baseline).adjusted(-words.rim, -words.rim, words.rim,
                                                                                   words.rim)


def card_pixmap(card: dict, width: int = 39, pictures: "art.Art | None" = None, font: QFont | None = None):
    """A card's face as a pixmap to set on a button, ``width`` pixels wide on the screen.  ``pictures`` is the art
    of the page the button is on: the face has the card's picture when the theme has one.  ``font`` is the font the
    page gives its cards: the face is made on a widget of its own, off the page, and without it the words on it
    -- the size of what a seal says, where the rank stands -- come out as the application's font has them.

    Needs a ``QApplication``.  Returns ``QPixmap``; declared without an annotation because PyQt5's type is not
    there when the package is read without Qt.
    """
    if QApplication.instance() is None:
        raise RuntimeError("card_pixmap needs a QApplication")
    ratio = 2.0                                  # drawn at twice the size, so that it stays sharp
    height = round(width * SIZES["hand"][1] / SIZES["hand"][0])
    width, height = round(width * ratio), round(height * ratio)     # the face is drawn at the size it is laid out for
    face = CardFace("hand")
    face.art = pictures                          # what ``art.of`` looks for on a page: the face is on none
    if font is not None:
        face.setFont(font)
    face.setFixedSize(width, height)
    face.set_card(card)
    pixmap = face.grab()
    face.deleteLater()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap
