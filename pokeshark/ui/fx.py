"""The motion of the page: what moves, and for how long.

The user's UI review of 2026-12-11 asked for motion that shows what an action came to (its third part): a card chosen in the
hand glides up out of the row and one the mouse rests on a little way; when a seat loses vigour a number rises from its card and
the card shakes (green and rising too when it gains); a card played -- out of my hand, or by another seat -- flies from where
it was to where the stage shows it, and for a moment a line shows the way from there to the card of the seat it is for; a card
a seat put on goes on from the stage to that seat's card; a card that was turned over (a judgement) turns into place there.
Each takes 120 to 650 milliseconds, and the speed the player chose (1×, 2×, 4×) shortens them alike; none of it holds the game up, and a place
where the person has to answer is never stepped over (the pauses are ``pacing``'s, as before).

Nothing moves on a page whose pauses are not real (``live`` says so: the tests give a pace without pauses), so that a test sees
every widget where its layout puts it.  What a game has no mechanism for is not drawn: nothing here stands for an evolution.

Every motion is one animation of this module's (``running`` says how many are going).  One that is cut short -- the page
closes, another game begins, a later motion is for the same widget, the widget it moved is destroyed, or more than ``CAP``
go at one time -- puts back what it was doing at once: a label it had put on the page goes, a card that was turning stands
face up, a card that was gliding stands where it was going.

What a motion is for, and what takes it back, is kept in a Python object of its own (``_Motion``) and never in a dynamic
property of the animation: PyQt keeps a widget given to ``setProperty()`` as a pointer to it, and once that widget is
destroyed reading the property back reads freed memory (the page died on it while the game of a test of the lobby went on
with no pause at all, each card of the hand let go while it still glided: PENDING 76 of 2026-12-12).
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable

from PyQt5.QtCore import (QEasingCurve, QObject, QPoint, QPauseAnimation, QParallelAnimationGroup, QPointF,
                           QPropertyAnimation, QVariantAnimation,
                          QRect, QRectF, QSequentialAnimationGroup, QSize, Qt, QVariantAnimation)
from PyQt5 import sip
from PyQt5.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen, QPixmap, QRegion
from PyQt5.QtWidgets import QGraphicsOpacityEffect, QLabel, QWidget

from . import art, theme
from .card import CardFace

LIFT_MS = 120
"""A card of the hand gliding to where it stands (raised, or back in the row)."""
FLOAT_MS = 650
"""A number rising from the card of a seat and fading."""
SHAKE_MS = 260
"""How long the card of a seat that lost vigour shakes."""
FLY_MS = 220
"""A card flying to the stage, from the hand or from the card of the seat that played it."""
TURN_MS = 300
"""A card of the stage that was turned over -- a judgement -- turning into place."""
TURNED = ("judgement", "judgement_replace")
"""The kinds of action (``model["stage"]["kind"]``, the cue of ``pacing``) whose card is turned over on the stage."""
SETTLED = ("result", "draw", "discard")
"""The kinds of action after which the cards on the stage are a settlement that is done, and stand half-seen
(``table_view.Stage``, 2026-12-20, the user's word: 结算完成的牌淡出为半透明).  ``result`` is the engine's own word that the
resolution of a card or of a skill is over -- its last cue; the draw and the discard are phases of a turn of their own,
and what the draw keeps on the stage is over.  A damage is not among them: it is told in the middle of an exchange, and
the next answer stands beside the cards again.  ``shark.js`` carries the same list (``SETTLED``)."""
SETTLE_MS = 450
"""How long the cards of the stage take to go half-seen, and to come back whole (``table_view.Stage``)."""
SETTLED_OPACITY = 0.45
"""How seen the cards of a settlement that is done are."""
TRAIL_MS = 840            # half the speed of before (2026-12-19, the user's word: it flashed by)
"""How long the line is seen that shows the way from a card played on the stage to the seat it is for -- once the card
has come to the stage (the user's UI review of 2026-12-11 asked for it)."""
TRAIL_GAP = 4
"""Between either end of that line and the edge of the card on the stage, and of the card of the seat."""
RING = 5
"""The radius of the ring where the line meets the seat's card."""
FLASH_MS = 440
"""How long the card of a seat is lit once a way has been run to it (``Fx.trail``)."""
FLASH_ROOM = 16
"""How far round that card its lighting is seen."""
MOTE_ROOM = 26
"""How far a mote of a way drifts off it: the room the overlay of the way leaves for them."""
RISE = 34
"""How far the number rises."""
SHAKE = (3, -3, 2, -1)
"""How far the card goes, right and left, at each step of its shake."""
CAP = 32
"""How many motions may go at one time; when one more begins, the oldest is ended first.  A game at its own pace -- the
pauses of ``pacing``, 160 milliseconds at the least -- had at most eleven going at once (2026-12-12, measured over twelve
whole games at 1×, 2× and 4×); a page made to go on with every pause at zero, as a test's does, had sixty, and under them
a glide of the hand outlived its card (PENDING 76)."""
NUMBER = ("color: {colour}; background: rgba(8, 26, 22, 190); border-radius: 8px; padding: 0 8px; "
          "font-size: 20px; font-weight: 700")


class _Turning(QWidget):
    """What stands over a card of the stage while the card turns: its face seen edge-on, opening (a widget cannot be
    turned in Qt, so the face is drawn narrower and narrower squashed, about the middle, until it is whole)."""

    def __init__(self, card: QWidget, picture: QPixmap) -> None:
        super().__init__(card.parentWidget())
        self._picture = picture
        self._open = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setGeometry(card.geometry())
        self.show()
        self.raise_()

    def open_(self, how: float) -> None:
        self._open = max(0.02, how)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.translate((self.width() - self.width() * self._open) / 2, 0)
        painter.scale(self._open, 1)
        painter.drawPixmap(0, 0, self._picture)


def _edge(box: QRect, toward: QRect) -> QPointF:
    """The point on the edge of ``box`` (``TRAIL_GAP`` outside it) that lies from the middle of ``box`` on the way to
    the middle of ``toward``."""
    middle = QPointF(box.center())
    way = QPointF(toward.center()) - middle
    if way.isNull():
        return middle
    along_x = (box.width() / 2 + TRAIL_GAP) / abs(way.x()) if way.x() else float("inf")
    along_y = (box.height() / 2 + TRAIL_GAP) / abs(way.y()) if way.y() else float("inf")
    return middle + way * min(along_x, along_y)


class _Trail(QWidget):
    """What stands over the game while the way is shown from the card of the seat that used a card to the card of the
    seat it is for (``Fx.trail``), in three moments (2026-12-20, the user's word: the trail was right, and 做得更加酷炫一点，
    比如有点粒子特效): the way is being RUN -- the line grows from the card towards the seat with a comet at its head,
    as long as a card takes to come to the stage; it HAS BEEN RUN -- a ring where it meets the seat's card, a ring that
    swells out of that and goes, and motes leaving the line, each as its own chance takes it; and all of it goes out with
    the line.  ``tick`` is driven by
    ``Fx.trail``.  Nothing clicks on it."""

    MOTES = 20

    def __init__(self, host: QWidget, start: QPointF, end: QPointF, colour: QColor) -> None:
        super().__init__(host)
        room = RING + MOTE_ROOM
        box = QRectF(start, end).normalized().adjusted(-room, -room, room, room).toAlignedRect()
        self._start, self._end, self._colour = start - QPointF(box.topLeft()), end - QPointF(box.topLeft()), colour
        self._t = 0.0                       # how far the whole run has gone, 0 to 1
        roll = random.Random((round(start.x()) * 7 + round(end.y()) * 13 + round(start.y()) * 3 + round(end.x())) & 0xFFFF)
        self._motes = [(roll.random(), roll.random() * math.tau, 8.0 + roll.random() * 18.0, roll.random())
                       for _ in range(self.MOTES)]
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setGeometry(box)
        self.show()
        self.raise_()

    def tick(self, t: float) -> None:
        """The whole run has gone ``t`` of its way, 0 to 1 (the running of the way first, then its fading)."""
        self._t = float(t)
        self.update()

    def _line(self, painter: QPainter, start: QPointF, end: QPointF) -> None:
        """The line of the way from ``start`` to ``end``: a soft glow under it, and the line itself."""
        glow = QColor(self._colour)
        glow.setAlpha(64)
        pen = QPen(glow, 5.0)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(start, end)
        pen = QPen(self._colour, 2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(start, end)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        colour, way = self._colour, self._end - self._start
        run = FLY_MS / (FLY_MS + TRAIL_MS)  # the share of the whole run in which the way is being run
        t = max(0.0, min(1.0, self._t))
        if t < run:
            grown = t / run
            eased = grown * grown * (3.0 - 2.0 * grown)
            tip = self._start + way * eased
            self._line(painter, self._start, tip)
            length = math.hypot(way.x(), way.y())
            if length > 0.5:
                # the comet: a tail that warms to white at its head, the head a spark in a bloom of the colour
                unit = QPointF(way.x() / length, way.y() / length)
                back = min(28.0, length * eased)
                tail = tip - unit * back
                heat = QLinearGradient(tail, tip)
                heat.setColorAt(0.0, QColor(colour.red(), colour.green(), colour.blue(), 0))
                heat.setColorAt(1.0, QColor(255, 255, 255, 235))
                pen = QPen(QBrush(heat), 2.6)
                pen.setCapStyle(Qt.RoundCap)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                painter.drawLine(tail, tip)
                bloom = QColor(colour)
                bloom.setAlpha(120)
                painter.setPen(Qt.NoPen)
                painter.setBrush(bloom)
                painter.drawEllipse(tip, 6.5, 6.5)
                painter.setBrush(QColor(255, 255, 255, 255))
                painter.drawEllipse(tip, 2.6, 2.6)
            return
        # the way has been run: the whole line, a ring where it meets the seat's card, a ring that swells out of that and
        # goes, and the motes leaving it
        self._line(painter, self._start, self._end)
        gone = (t - run) / (1.0 - run)
        swell = gone / 0.5
        if 0.0 <= swell < 1.0:             # the swelling ring: half as wide as the standing one, to thrice and a half, going out
            pen = QPen(QColor(colour.red(), colour.green(), colour.blue(), int(225 * (1.0 - swell))), 2.2 * (1.0 - swell) + 0.6)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            reach = RING * (0.5 + 2.9 * swell)
            painter.drawEllipse(self._end, reach, reach)
        painter.setPen(Qt.NoPen)
        painter.setBrush(colour)
        painter.drawEllipse(self._end, RING, RING)
        painter.setBrush(QColor(255, 255, 255, 170))
        painter.drawEllipse(self._end, 1.8, 1.8)
        for along, angle, reach, delay in self._motes:
            life = (gone - delay * 0.3) / 0.7
            if life <= 0.0 or life >= 1.0:
                continue
            x = self._start.x() + way.x() * along + math.cos(angle) * reach * life
            y = self._start.y() + way.y() * along + math.sin(angle) * reach * life
            mote = QColor(colour)
            mote.setAlpha(int(215 * (1.0 - life)))
            painter.setBrush(mote)
            radius = 3.4 - 2.2 * life
            painter.drawEllipse(QPointF(x, y), radius, radius)


class _Flash(QWidget):
    """What stands over the game for a moment once a way has been run to the card of a seat (``Fx.trail``): the card is
    lit in the colour of the way -- an outline that swells out and goes, and a faint light in the card with it
    (2026-12-20, the user's word: more show in the trail).  ``tick`` is driven by ``Fx.trail``.  Nothing clicks on it."""

    def __init__(self, host: QWidget, card: QRect, colour: QColor) -> None:
        super().__init__(host)
        box = card.adjusted(-FLASH_ROOM, -FLASH_ROOM, FLASH_ROOM, FLASH_ROOM)
        self._card = QRectF(card).translated(-box.topLeft())
        self._colour = colour
        self._t = 0.0
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setGeometry(box)
        self.show()
        self.raise_()

    def tick(self, t: float) -> None:
        """The lighting has gone ``t`` of its course, 0 to 1."""
        self._t = float(t)
        self.update()

    def paintEvent(self, _event) -> None:
        t = max(0.0, min(1.0, self._t))
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        light = QColor(self._colour)
        light.setAlpha(int(64 * (1.0 - t)))
        painter.setPen(Qt.NoPen)
        painter.setBrush(light)
        painter.drawRoundedRect(self._card.adjusted(-2.0 - 5.0 * t, -2.0 - 5.0 * t, 2.0 + 5.0 * t, 2.0 + 5.0 * t), 11.0, 11.0)
        edge = QColor(self._colour)
        edge.setAlpha(int(225 * (1.0 - t)))
        painter.setPen(QPen(edge, max(0.6, 3.0 - 2.4 * t)))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(self._card.adjusted(-2.0 - 9.0 * t, -2.0 - 9.0 * t, 2.0 + 9.0 * t, 2.0 + 9.0 * t), 11.0, 11.0)


class _Motion:
    """One motion going: its animation; the widget it moves -- None for what stands on the page on its own (a label that
    flies, a trail) --; what takes it back when it is cut short (``undo``); and ``moves``, whether it changes where its
    widget stands (a glide or a shake), so that one for the same widget ends the one before it.  A Python object on
    purpose: the module says why nothing of it is kept in a property of the animation."""

    __slots__ = ("animation", "target", "undo", "moves")

    def __init__(self, animation: QObject, target: QWidget | None, undo: Callable[[], None], moves: bool) -> None:
        self.animation = animation
        self.target = target
        self.undo = undo
        self.moves = moves


class Fx(QObject):
    """The motion of one page.  ``live`` says whether anything moves there (the module says); the speed is the page's."""

    def __init__(self, page, live: Callable[[], bool]) -> None:
        super().__init__(page)
        self._page = page
        self._live = live
        self._motions: list[_Motion] = []

    def on(self) -> bool:
        """Whether anything moves on this page now."""
        try:
            return bool(self._live()) and self._page.speed() > 0
        except RuntimeError:                           # the page is gone
            return False

    def ms(self, base: int) -> int:
        """How long a motion of ``base`` milliseconds lasts at the speed chosen (``_ms``): for the pieces of the page
        that change by themselves and are not motions of ``fx`` -- the cards of the stage going half-seen."""
        return self._ms(base)

    def running(self) -> int:
        """How many motions are going on now."""
        return len(self._motions)

    def targets(self) -> tuple:
        """The widgets the motions that are going move, the oldest first; None for each that stands on the page on its
        own (a label that flies, a trail)."""
        return tuple(motion.target for motion in self._motions)

    def _ms(self, base: int) -> int:
        """How long a motion of ``base`` milliseconds lasts at the speed chosen."""
        return max(40, round(base / max(1, self._page.speed())))

    def stop(self) -> None:
        """End every motion now (the page closes, or another game begins)."""
        for motion in list(self._motions):
            self._end(motion)

    def _end(self, motion: _Motion, gone: bool = False) -> None:
        """Stop ``motion`` before it is over: what it was still doing is taken back at once (its ``undo``), and it goes.
        ``gone`` says it is ended because the widget it moved is being destroyed (``_gone``): then its signal is left to
        go with the widget, and what the motion put on the page is taken off before that."""
        if motion not in self._motions:
            return                                     # over already
        self._motions.remove(motion)
        try:
            motion.animation.stop()
        except RuntimeError:
            pass                                       # the page is gone
        try:
            motion.undo()
        except RuntimeError:
            pass                                       # what it stood on is gone: a card let go while it glided
        if not gone:
            self._listen(motion, False)
        try:
            motion.animation.deleteLater()
        except RuntimeError:
            pass                                       # gone with the page

    def _run(self, animation: QObject, target: QWidget | None, undo: Callable[[], None], moves: bool = False) -> None:
        """Start ``animation``, which moves ``target`` (None for what stands on the page on its own) and whose taking-back is
        ``undo``; ``moves`` says that it changes where its target stands, so the motion there was for the same widget is
        ended first.  No more than ``CAP`` motions go at one time: when one more begins, the oldest is ended.  A motion
        is over when its animation is, and when the widget it moved goes."""
        for going in list(self._motions):
            if going.animation is not animation and going.moves and going.target is target:
                self._end(going)
        while len(self._motions) >= CAP:
            self._end(self._motions[0])
        motion = _Motion(animation, target, undo, moves)
        finished = getattr(animation, "finished", None)
        if finished is not None:
            finished.connect(lambda: self._over(animation))
        self._motions.append(motion)
        self._listen(motion, True)
        animation.start()

    def _over(self, animation: QObject) -> None:
        """``animation`` has run its course: its motion is over."""
        for index, motion in enumerate(self._motions):
            if motion.animation is animation:
                del self._motions[index]
                self._listen(motion, False)
                break
        try:
            animation.deleteLater()
        except RuntimeError:
            pass                                       # gone with the page

    def _gone(self, _widget: QObject) -> None:
        """A widget that a motion moved is being destroyed: every motion whose widget is gone is ended now, and is not
        looked for again.  The widget the signal hands over is not the wrapper the motion holds (PyQt makes a new one for
        an object in destruction), so the motions are told by whether the widget each holds is deleted."""
        for motion in list(self._motions):
            if motion.target is not None and sip.isdeleted(motion.target):
                self._end(motion, gone=True)

    def _listen(self, motion: _Motion, on: bool) -> None:
        """Hear when the widget ``motion`` moves goes -- once for all the motions that name it while any of them goes."""
        target = motion.target
        if target is None:
            return
        others = any(other is not motion and other.target is target for other in self._motions)
        try:
            if on and not others:
                target.destroyed[QObject].connect(self._gone)
            elif not on and not others:
                target.destroyed[QObject].disconnect(self._gone)
        except (RuntimeError, TypeError):
            pass                                       # the widget is gone already, or nothing was connected

    @staticmethod
    def _label(text: str, host: QWidget, where: QPoint, style: str = "") -> QLabel:
        """A label of the page's that nothing clicks on (a number that rises, a card that flies), shown over all."""
        label = QLabel(text, host)
        if style:
            label.setStyleSheet(style)
        label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        label.adjustSize()
        label.move(where)
        label.setGraphicsEffect(QGraphicsOpacityEffect(label))
        label.show()
        label.raise_()
        return label

    def _fade(self, widget: QWidget, ms: int) -> QPropertyAnimation:
        gone = QPropertyAnimation(widget.graphicsEffect(), b"opacity", self)
        gone.setDuration(ms)
        gone.setStartValue(1.0)
        gone.setEndValue(0.0)
        gone.setEasingCurve(QEasingCurve.InQuad)
        return gone

    def _float(self, label: QLabel, rise: QPoint, ms: int) -> None:
        """``label`` goes from where it is to ``rise`` further and fades on the way, then goes itself."""
        home = label.pos()
        glide = QPropertyAnimation(label, b"pos", self)
        glide.setDuration(ms)
        glide.setStartValue(home)
        glide.setEndValue(home + rise)
        glide.setEasingCurve(QEasingCurve.OutCubic)
        both = QParallelAnimationGroup(self)
        both.addAnimation(glide)
        both.addAnimation(self._fade(label, ms))
        both.finished.connect(label.deleteLater)
        self._run(both, None, label.deleteLater)

    # -- the hand --------------------------------------------------------------------------------------------------------

    def move(self, widget: QWidget, where: QPoint) -> None:
        """Put ``widget`` (a card of the hand) at ``where`` in its parent's pixels, gliding there when it stood somewhere
        else."""
        if not self.on() or widget.parentWidget() is None or widget.pos() == where or not widget.isVisible():
            widget.move(where)
            return
        glide = QPropertyAnimation(widget, b"pos", self)
        glide.setDuration(self._ms(LIFT_MS))
        glide.setStartValue(widget.pos())
        glide.setEndValue(where)
        glide.setEasingCurve(QEasingCurve.OutCubic)
        self._run(glide, widget, lambda: widget.move(where), moves=True)

    # -- the seats -------------------------------------------------------------------------------------------------------

    def number(self, card: QWidget, text: str, colour: str) -> None:
        """``text`` rises from the middle of ``card`` (the card of a seat that lost or gained vigour) and fades."""
        host = card.parentWidget()
        if not self.on() or host is None:
            return
        label = self._label(text, host, QPoint(0, 0), NUMBER.format(colour=theme.TOKENS[colour]))
        label.move(card.x() + (card.width() - label.width()) // 2, card.y() + card.height() // 2 - label.height() // 2)
        self._float(label, QPoint(0, -RISE), self._ms(FLOAT_MS))

    def shake(self, card: QWidget) -> None:
        """``card`` (the card of a seat that lost vigour) shakes where it stands, and stands there again."""
        if not self.on() or card.parentWidget() is None:
            return
        home = card.pos()
        shake = QPropertyAnimation(card, b"pos", self)
        shake.setDuration(self._ms(SHAKE_MS))
        shake.setStartValue(home)
        shake.setEndValue(home)
        for index, step in enumerate(SHAKE, start=1):
            shake.setKeyValueAt(index / (len(SHAKE) + 1), home + QPoint(step, 0))
        self._run(shake, card, lambda: card.move(home), moves=True)

    # -- a card from the hand, or from a seat, to the stage ----------------------------------------------------------------

    def fly(self, face: QPixmap | None, source: QRect, target: QRect) -> None:
        """``face`` (the picture of a card, ``face_of``) flies from ``source`` to ``target`` -- a card played, to where
        the stage shows it; a card a seat put on, on from the stage to the card of that seat --, both in the pixels of
        the page's game, and fades on the way."""
        host = self._page.game
        if not self.on() or face is None or source.isEmpty() or target.isEmpty():
            return
        label = self._label("", host, source.topLeft())
        label.setPixmap(face)
        label.resize(face.size())
        shift = target.topLeft() - source.topLeft()
        ms = self._ms(FLY_MS)
        glide = QPropertyAnimation(label, b"pos", self)
        glide.setDuration(ms)
        glide.setStartValue(source.topLeft())
        glide.setEndValue(target.topLeft())
        glide.setEasingCurve(QEasingCurve.OutCubic)
        both = QParallelAnimationGroup(self)
        both.addAnimation(glide)
        both.addAnimation(self._fade(label, ms))
        both.finished.connect(label.deleteLater)
        self._run(both, None, label.deleteLater)

    def trail(self, source: QRect, target: QRect, colour: str = "target") -> None:
        """A line from ``source`` (the card of the seat that used the card, in the pixels of the game) to ``target``
        (the card of the seat the play is for): it is seen once the card has come to the stage, for ``TRAIL_MS``, and
        goes.  ``colour`` is a token of the theme: the one of what can be chosen, or of a loss."""
        host = self._page.game
        if not self.on() or source.isEmpty() or target.isEmpty():
            return
        start, end = _edge(source, target), _edge(target, source)
        if start == end:
            return
        over = _Trail(host, start, end, QColor(theme.TOKENS[colour]))
        over.setGraphicsEffect(QGraphicsOpacityEffect(over))
        shown = QSequentialAnimationGroup(self)
        pause = QPauseAnimation(self)
        pause.setDuration(self._ms(FLY_MS))
        shown.addAnimation(pause)
        shown.addAnimation(self._fade(over, self._ms(TRAIL_MS)))
        drift = QVariantAnimation(self)                   # the motes' clock, beside the pause and the fade
        drift.setStartValue(0.0)
        drift.setEndValue(1.0)
        drift.setDuration(self._ms(FLY_MS + TRAIL_MS))
        drift.valueChanged.connect(over.tick)
        both = QParallelAnimationGroup(self)
        both.addAnimation(shown)
        both.addAnimation(drift)
        both.finished.connect(over.deleteLater)
        self._run(both, None, over.deleteLater)
        # ... and the card of the seat it is for is lit once the way has been run to it (it stands hidden till then)
        flash = _Flash(host, target, QColor(theme.TOKENS[colour]))
        flash.hide()
        lit = QSequentialAnimationGroup(self)
        pause = QPauseAnimation(self)
        pause.setDuration(self._ms(FLY_MS))
        pause.finished.connect(flash.show)
        lit.addAnimation(pause)
        clock = QVariantAnimation(self)
        clock.setStartValue(0.0)
        clock.setEndValue(1.0)
        clock.setDuration(self._ms(FLASH_MS))
        clock.valueChanged.connect(flash.tick)
        lit.addAnimation(clock)
        lit.finished.connect(flash.deleteLater)
        self._run(lit, None, flash.deleteLater)

    def turn(self, card: QWidget) -> None:
        """``card`` (a card of the stage that was turned over, a judgement) turns into place: edge-on, it comes face up.
        It stands face up again at once wherever the motion is cut short."""
        if not self.on() or card.parentWidget() is None or card.isHidden():
            return
        picture = card.grab()
        card.hide()
        over = _Turning(card, picture)

        def upright() -> None:
            """The card stands as it did, whatever became of the motion."""
            over.hide()
            over.setParent(None)
            over.deleteLater()
            card.show()

        opening = QVariantAnimation(self)
        opening.setDuration(self._ms(TURN_MS))
        opening.setStartValue(0.04)
        opening.setEndValue(1.0)
        opening.setEasingCurve(QEasingCurve.OutCubic)
        opening.valueChanged.connect(lambda how: over.open_(float(how)))
        opening.finished.connect(upright)
        self._run(opening, card, upright)

    def face_of(self, card: dict, size: QSize, bare: bool = False):
        """The face of ``card`` at the size of a card on the stage, as a picture to fly (``card.card_pixmap``'s way).
        ``bare``: nothing stands behind the face's rounded corners -- the picture is transparent there --, as the copy of a card dragged
        on the page has to be (``SharkPage._drag_start``): a grab of the face stands on the window's own ground, and the copy showed four
        light corners over the table (2026-12-26)."""
        face = CardFace("hand")
        face.art = art.of(self._page)
        face.setFont(self._page.font())            # laid out as the card it is a copy of: a card off the page would have the application's font
        face.setFixedSize(size)
        face.set_card(card)
        if not bare:
            picture = face.grab()
        else:
            ratio = self._page.devicePixelRatioF()
            picture = QPixmap(round(size.width() * ratio), round(size.height() * ratio))
            picture.setDevicePixelRatio(ratio)
            picture.fill(Qt.transparent)
            face.render(picture, QPoint(), QRegion(), QWidget.DrawChildren)      # the face alone: no window background under it
        face.hide()
        face.setParent(None)
        face.deleteLater()
        return picture

    def back_of(self, size: QSize):
        """The back of a card at ``size``, as a picture to fly: what a drawn card flies under (the draw phase,
        ``SharkPage._draw_phase_motion``).  A painted one where the theme has no picture of a back, as the piles draw."""
        pictures = art.of(self._page)
        if pictures is not None:
            back = pictures.rounded(pictures.address("card_back"), size, self._page.devicePixelRatioF())
            if back is not None:
                return back
        picture = QPixmap(size)
        picture.fill(Qt.transparent)
        painter = QPainter(picture)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(QPen(QColor(theme.TOKENS["border"]), 1.2))
        painter.setBrush(QColor(theme.TOKENS["card"]))
        painter.drawRoundedRect(QRectF(0.5, 0.5, size.width() - 1, size.height() - 1), 5, 5)
        painter.end()
        return picture


def of(widget) -> Fx | None:
    """The motion of the page ``widget`` is on; None when it is on no page that moves (a piece of the page drawn on its own
    moves nothing)."""
    node = widget
    while node is not None:
        found = getattr(node, "fx", None)
        if isinstance(found, Fx):
            return found
        node = node.parentWidget()
    return None
