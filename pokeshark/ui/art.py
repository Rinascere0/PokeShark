"""The art of the theme on the desktop page: its pictures and its font, read from the theme's files once and kept.

A theme says what art it has by what stands in its ``art`` directory (``presenter.find_art``), and the model carries
the addresses (``art/card/tao.png``).  The page makes one ``Art`` for its theme (``SharkPage.art``); every piece of
the page asks it for a picture by an address -- the address the model gives a card or a hero, or the theme's own for
the table, the card back and the frames of the keys (``root``) -- and gets None when the theme has none there, and
then draws what it drew before, without it.  A page of words alone (a theme without an ``art`` directory) looks as it
did before there was art.

The host may keep pictures of its own for the heroes the theme has no portrait of (Pokemon Battle Env: the sprites of
the fifty heroes named after Pokemon, which stay out of this repository).  The page is told where they are when it is
made (``SharkPage(sprites=...)``: a directory), and asks for one by ``sprite:<name>`` -- a name the page makes of the
hero's id, never anything a model or a page carries (``SPRITE_NAME``): only a file of that name in that directory is
read.  An animated file gives its first frame.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFont, QFontDatabase, QPainter, QPainterPath, QPixmap

from pokeshark import presenter

LOG = logging.getLogger("pokeshark.ui")
SPRITE = "sprite:"
"""How a page names a picture the host keeps (a sprite of a hero the theme has no portrait of): ``sprite:<name>``."""
SPRITE_NAME = re.compile(r"[a-z0-9_-]{1,40}")
"""A name a file of the sprites may have: lower-case letters, digits, ``_`` and ``-``."""
SPRITE_FILES = (".gif", ".png", ".jpg", ".webp")
CORNER = 0.2
"""The share of the height of a key's frame that each corner takes: the corners are drawn as they are, the edges
and the middle are stretched to the key (``frame``)."""
BACK_ROUND = 38 / 504
"""The round of the corners of the back of a card, as a share of its width (the picture of the back keeps the dark of
the corners of the card it was cut out of: ``rounded``)."""
_families: dict[str, str | None] = {}
"""The font files loaded into this application, by their path, and the family Qt gives each (the lobby may make more
than one page; a file is loaded once)."""


class Art:
    """The pictures of one theme.  Needs a ``QApplication``: it is made by the page, on the thread of the window."""

    def __init__(self, theme: presenter.Theme, sprites=None) -> None:
        self._theme = theme
        self._sprites = Path(sprites) if sprites else None     # where the host keeps the sprites, when it said so
        self.simple = False
        """简易版 (the key of the same name on the line above the table, 2026-12-29): the page draws every card as
        paper -- the words on it alone, no picture of the theme anywhere on it -- while this is set.  The pieces ask
        it the way they ask for the pictures themselves (``art.of``), so a card drawn on the page follows the key
        wherever it stands (``ui.card.place``, ``CardFace.has_face``); the portraits of the heroes, the table and the
        back of a card are not cards' faces and keep their pictures."""
        self._pictures: dict[str | None, QPixmap | None] = {}
        self._scaled: dict[tuple, QPixmap | None] = {}
        self._fitted: dict[tuple, QPixmap | None] = {}
        self._stretched: dict[tuple, QPixmap | None] = {}
        self._tinted: dict[tuple, QPixmap | None] = {}
        self._rounded: dict[tuple, QPixmap | None] = {}
        self._family: str | None = None
        self._asked = False                 # whether the font of the theme was asked for already

    def has(self, address: str | None) -> bool:
        """Whether the theme has a picture at ``address`` that Qt could read."""
        return self.picture(address) is not None

    def picture(self, address: str | None) -> QPixmap | None:
        """The picture at ``address``, as it is in the file; None when the theme has none there or it cannot be read."""
        if address not in self._pictures:
            if isinstance(address, str) and address.startswith(SPRITE):
                self._pictures[address] = self._sprite(address[len(SPRITE):])
                return self._pictures[address]
            path = self._theme.art_path(address)
            picture = None
            if path is not None:
                read = QPixmap(str(path))
                if read.isNull():
                    LOG.warning("the picture %s of the theme cannot be read", address)
                else:
                    picture = read
            self._pictures[address] = picture
        return self._pictures[address]

    def address(self, kind: str) -> str | None:
        """The address at which the model names the theme's picture ``kind``; None when the theme has none."""
        return self._theme.art.get(kind)

    def root(self, kind: str, tint: QColor | None = None) -> QPixmap | None:
        """The picture of the theme's own (``presenter.ART_KINDS``: the table, the card back, the two frames of the
        keys), as it is in the file or with ``tint`` laid over it; None when the theme has none."""
        address = self._theme.art.get(kind)
        return self.picture(address) if tint is None else self.tinted(address, tint)

    def scaled(self, address: str | None, size: QSize, ratio: float = 1.0) -> QPixmap | None:
        """The picture at ``address`` scaled smooth to cover ``size`` -- ``size`` as it stands on the screen, drawn
        for a device where a pixel is ``ratio`` screen pixels wide.  It is kept: a page asks for the same few sizes
        at every model."""
        key = (address, size.width(), size.height(), round(ratio, 3))
        if key not in self._scaled:
            picture = self.picture(address)
            if picture is not None:
                wanted = QSize(max(1, round(size.width() * ratio)), max(1, round(size.height() * ratio)))
                picture = picture.scaled(wanted, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                picture.setDevicePixelRatio(ratio)
            self._scaled[key] = picture
        return self._scaled[key]

    def fitted(self, address: str | None, size: QSize, ratio: float = 1.0) -> QPixmap | None:
        """The picture at ``address`` standing whole inside ``size``, in the middle of it (a sprite of the host, not a
        picture to cover the window): AT ITS OWN SIZE where that fits, scaled smooth down to fit where it does not.  (Until
        2026-12-20 every sprite was drawn as large as the window whatever its own size: the avatars of the Pokémon, most of
        them 40 to 120 px, were blown up to the 88 px of a card's window and blurred -- and to the 176 of a broad card's.
        The user's word: 对方角色卡中宝可梦的avatar gif，被放的太大了.)  A pixel of the picture is a pixel of the page: where
        the device pixel ratio is not 1 the picture is scaled smooth to keep that size on the screen.  It is kept, as
        ``scaled`` is."""
        key = (address, size.width(), size.height(), round(ratio, 3))
        if key not in self._fitted:
            picture = self.picture(address)
            if picture is not None:
                own = picture.size()
                share = min(1.0, size.width() / own.width(), size.height() / own.height())
                wanted = QSize(max(1, round(own.width() * share * ratio)), max(1, round(own.height() * share * ratio)))
                if wanted != own:
                    picture = picture.scaled(wanted, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                picture.setDevicePixelRatio(ratio)
            self._fitted[key] = picture
        return self._fitted[key]

    def stretched(self, address: str | None, size: QSize, ratio: float = 1.0) -> QPixmap | None:
        """The picture at ``address`` scaled smooth to exactly ``size`` -- nothing of it cut away and no room left, for
        a picture that is the whole front of a card and has its blanks (the pill of the index, the seal) where the page
        writes into them (``ui.card``, ``presenter.FACES``).  The face pictures are of one shape, that of the cards, so
        it is nowhere pulled out of shape.  It is kept, as ``scaled`` is."""
        key = (address, size.width(), size.height(), round(ratio, 3))
        if key not in self._stretched:
            picture = self.picture(address)
            if picture is not None:
                wanted = QSize(max(1, round(size.width() * ratio)), max(1, round(size.height() * ratio)))
                picture = picture.scaled(wanted, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
                picture.setDevicePixelRatio(ratio)
            self._stretched[key] = picture
        return self._stretched[key]

    def rounded(self, address: str | None, size: QSize, ratio: float = 1.0) -> QPixmap | None:
        """The picture at ``address`` scaled smooth to cover ``size``, as ``scaled`` does, with its corners cut by the
        round of the back of a card (``BACK_ROUND`` of its width).  The theme's picture of the back was cut out of a
        card and keeps the dark of that card's corners (``tools/make_faces.py``): drawn as it is, four dark corners
        would stand on the table (the web page cuts them by ``border-radius``).  It is kept, as ``scaled`` is."""
        key = (address, size.width(), size.height(), round(ratio, 3))
        if key not in self._rounded:
            picture = self.scaled(address, size, ratio)
            if picture is not None:
                cut = QPixmap(picture.size())
                cut.setDevicePixelRatio(picture.devicePixelRatio())
                cut.fill(Qt.transparent)
                painter = QPainter(cut)
                painter.setRenderHint(QPainter.Antialiasing, True)
                wide, high = size.width(), size.height()
                radius = BACK_ROUND * wide
                path = QPainterPath()
                path.addRoundedRect(QRectF(0, 0, wide, high), radius, radius)
                painter.setClipPath(path)
                painter.drawPixmap(0, 0, picture)
                painter.end()
                picture = cut
            self._rounded[key] = picture
        return self._rounded[key]

    def _sprite(self, name: str) -> QPixmap | None:
        """The file ``name`` among the sprites the host keeps, as it is in the file (the first frame of an animated
        one); None when the host said of no directory, when ``name`` is not one a file may have, or when there is no
        such file or Qt cannot read it."""
        if self._sprites is None or not SPRITE_NAME.fullmatch(name):
            return None
        for ending in SPRITE_FILES:
            path = self._sprites / (name + ending)
            if not path.is_file():
                continue
            read = QPixmap(str(path))
            if read.isNull():
                LOG.warning("the sprite %s cannot be read", path.name)
                return None
            return read
        return None

    def tinted(self, address: str | None, colour: QColor) -> QPixmap | None:
        """The picture at ``address`` with ``colour`` laid over what is drawn in it (its transparent parts stay so):
        a frame lit under the mouse, or darkened while its key does nothing."""
        key = (address, colour.rgba())
        if key not in self._tinted:
            picture = self.picture(address)
            if picture is not None:
                picture = picture.copy()
                painter = QPainter(picture)
                painter.setCompositionMode(QPainter.CompositionMode_SourceAtop)
                painter.fillRect(picture.rect(), colour)
                painter.end()
            self._tinted[key] = picture
        return self._tinted[key]

    def family(self) -> str | None:
        """The family to write names in (the font of the theme, under the name Qt gives it), or None when the theme
        has none or Qt cannot load it."""
        if not self._asked:
            self._asked = True
            address = self._theme.art["font"]
            path = self._theme.art_path(address) if address is not None else None
            self._family = load_font(path) if path is not None else None
        return self._family

    def font(self, base, pixels: int, bold: bool = False) -> QFont:
        """The font ``base`` (the page's) at ``pixels`` and in the family of the theme when it has one.  A word the
        family does not have is drawn in the page's own font: Qt falls back by itself."""
        font = QFont(base)
        font.setPixelSize(pixels)
        font.setBold(bold)
        family = self.family()
        if family is not None:
            font.setFamily(family)
        return font


def load_font(path: Path) -> str | None:
    """Load the font file ``path`` into this application (once) and answer the family its letters are asked by;
    None when Qt cannot load it."""
    key = str(path)
    if key not in _families:
        identifier = QFontDatabase.addApplicationFont(key)
        families = QFontDatabase.applicationFontFamilies(identifier) if identifier >= 0 else []
        if identifier < 0:
            LOG.warning("the font %s of the theme cannot be loaded", path.name)
        _families[key] = families[0] if families else None
    return _families[key]


def of(widget) -> Art | None:
    """The art of the page ``widget`` is on; None when it is on no page of the game (a piece of the page drawn on
    its own draws without)."""
    node = widget
    while node is not None:
        found = getattr(node, "art", None)
        if isinstance(found, Art):
            return found
        node = node.parentWidget()
    return None


def scaled(pictures: Art | None, address: str | None, size: QSize, ratio: float = 1.0) -> QPixmap | None:
    """``Art.scaled`` of ``pictures``; None without one."""
    return pictures.scaled(address, size, ratio) if pictures is not None else None


def font(pictures: Art | None, base, pixels: int, bold: bool = False) -> QFont:
    """``Art.font`` of ``pictures``, or the page's own font without one."""
    if pictures is None:
        made = QFont(base)
        made.setPixelSize(pixels)
        made.setBold(bold)
        return made
    return pictures.font(base, pixels, bold)


def in_window(painter: QPainter, picture: QPixmap, window: QRectF, radius: float, corner: QPointF | None = None) -> None:
    """Draw ``picture`` (one scaled to cover ``window``) over ``window``, cut to its rounded shape, from ``corner``
    (its top left corner) -- by default the window's own.  A picture scaled smooth is drawn at whole pixels, or every
    pixel of it is blended with its neighbour."""
    clip = QPainterPath()
    clip.addRoundedRect(window, radius, radius)
    painter.save()
    painter.setClipPath(clip)
    painter.drawPixmap(window.topLeft() if corner is None else corner, picture)
    painter.restore()


def frame(painter: QPainter, picture: QPixmap, width: float, height: float) -> None:
    """Draw ``picture`` as the frame of a key ``width`` by ``height`` logical pixels wide and tall: its four corners
    as they are (``CORNER`` of its height each), its edges and its middle stretched to the rest.  Drawn in the pixels
    of the device, whatever their size."""
    ratio = painter.device().devicePixelRatioF()
    painter.save()
    painter.scale(1 / ratio, 1 / ratio)
    side = picture.width(), picture.height()
    corner = max(1, round(side[1] * CORNER))
    shown = max(1, round(corner * height * ratio / side[1]))
    whole = (0.0, width * ratio, height * ratio)
    columns = (0, corner, side[0] - corner, side[0])
    rows = (0, corner, side[1] - corner, side[1])
    across = (0, shown, whole[1] - shown, whole[1])
    down = (0, shown, whole[2] - shown, whole[2])
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    for row in range(3):
        for column in range(3):
            painter.drawPixmap(QRectF(across[column], down[row], across[column + 1] - across[column],
                                      down[row + 1] - down[row]), picture,
                              QRectF(columns[column], rows[row], columns[column + 1] - columns[column],
                                     rows[row + 1] - rows[row]))
    painter.restore()
