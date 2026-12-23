"""The pieces of the desktop page since the user's UI review of 2026-12-11, each on its own (``tests/test_shark_ui.py`` has the
page as a whole): how the hand is measured; how the table chooses where the seats stand -- with as many as eight, more than a
game of the rules has (until 2026-12-12 seven or more raised an error on the page: the layouts for them had been looked at in
pictures made by hand and never laid by a test); the two kinds of a seat's card; the keys of the log; the least size of the page
and its layout, at once; the motion; and the sprites the host keeps for the heroes the theme has no portrait of.  Every
number is what a probe printed under the font the gates run with (``FONTCONFIG_FILE``), or how things stand to each other.
Skipped without PyQt5.
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import tempfile
import time
import unittest
import zlib
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5 import sip
    from PyQt5.QtCore import QEvent, QPoint, QRect, QRectF, QSize
    from PyQt5.QtTest import QTest
    from PyQt5.QtWidgets import QApplication, QLabel
except ImportError:                                       # pragma: no cover
    raise unittest.SkipTest("PyQt5 is not installed")

from pokeshark import pacing, presenter
from pokeshark.data import cards as card_data
from pokeshark.ui import art as art_ui
from pokeshark.ui import card as card_ui
from pokeshark.ui import fx as fx_ui
from pokeshark.ui import hand as hand_ui
from pokeshark.ui import seat as seat_ui
from pokeshark.ui import table_view as view_ui
from tests import sample_views
from tests import test_shark_ui as T

APP = None


def setUpModule():
    global APP
    T.setUpModule()
    APP = T.APP


GIF = (b"GIF89a\x01\x00\x01\x00\x81\x00\x00\xff\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00!\xff\x0bNETSCAPE2.0"
       b"\x03\x01\x00\x00\x00!\xf9\x04\x00\x0a\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x08\x04\x00\x01"
       b"\x04\x04\x00!\xf9\x04\x01\x0a\x00\x01\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x81\x00\x00\xff\x00\x00\x00"
       b"\x00\x00\x00\x00\x00\x00\x08\x04\x00\x01\x04\x04\x00;")
"""An animated picture of one pixel: its first frame is red."""
PNG = (b"\x89PNG\x0d\x0a\x1a\x0a\x00\x00\x00\x0dIHDR\x00\x00\x00\x02\x00\x00\x00\x01\x08\x06\x00\x00\x00\xf4\x22"
       b"\x7f\x8a\x00\x00\x00\x11IDATx\x9ccd\xf8\xcf\xf0\x9f\x81\x81\x81\x01\x00\x0c\x06\x02\x00\x84\xfb\x0b\x80"
       b"\x00\x00\x00\x00IEND\xaeB`\x82")
"""A picture two pixels wide and one high, green."""


def solid_png(width: int, height: int, colour: tuple[int, int, int]) -> bytes:
    """A picture of ``width`` by ``height`` pixels of one colour, made with the standard library: a PNG of 8 bits a channel, each
    row told flat.  (The two pictures above are the bytes Pillow makes, written down by a script.)"""
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xffffffff)
    rows = b"".join(b"\x00" + bytes(colour) * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class HandMeasureTests(unittest.TestCase):
    """The user's review of 2026-12-11 (牌少时整张，牌多时再叠): a hand is drawn with its cards whole wherever they fit -- and since
    2026-12-20 always at the largest card of its page (the user's word: 己方手牌中的则明显偏小，和牌桌上的对齐), one under the next
    where they do not: the ``hand`` card, the ``stage`` card's own, on a page that is not tall enough for the wide card."""

    def test_the_hand_is_whole_at_the_largest_size_whose_cards_fit_and_overlapped_where_none_does(self):
        measure = hand_ui.HandView._measure
        self.assertEqual(hand_ui.WHOLE, ("hand", "small", "mid"))
        for count in (0, 1, 2, 3):                         # few cards: the full size, one against the next (2026-12-19: no gap)
            for width in (436, 482, 550, 680):
                self.assertEqual(measure(count, width), ("hand", 104.0), (count, width))
        # more cards than stand side by side whole: the hand card still, each showing a strip of itself (until 2026-12-20 the hand
        # went down a size here: ('mid', 84.0), ('small', 92.0), ... -- a card smaller than the stage's)
        self.assertEqual([(name, round(step, 2)) for name, step in
                          (measure(count, width) for count, width in ((4, 436), (5, 436), (5, 482), (5, 550), (6, 436), (6, 482), (6, 550),
                                                                       (7, 680), (8, 550), (14, 436)))],
                         [("hand", 104.0), ("hand", 80.0), ("hand", 91.5), ("hand", 104.0), ("hand", 64.0), ("hand", 73.2),
                          ("hand", 86.8), ("hand", 94.0), ("hand", 62.0), ("hand", 24.62)])
        for tall, largest in ((0, "hand"), (760, hand_ui.WIDE)):   # and always the largest card of the page: whole; or a card and
            for count in range(1, 21):                             # the room after it between two while they fit, never less
                for width in (300, 436, 482, 550, 680, 800):       # than LEAST
                    name, step = measure(count, width, 0, tall)
                    room = max(width, 200) - 2 * hand_ui.SIDE
                    self.assertEqual(name, largest, (count, width, tall))
                    if count > 1:
                        self.assertEqual(step, min(float(card_ui.SIZES[name][0] + hand_ui.GAP),
                                                   max(float(hand_ui.LEAST), (room - card_ui.SIZES[name][0]) / (count - 1))), (count, width, tall))


    def test_with_cards_of_mine_on_loan_in_the_row_the_hand_goes_down_a_size_as_long_as_it_can_be_read(self):
        """The last ``kept`` cards of the row are cards of mine on loan (2026-12-12, the user's sixth list): whole each, after a
        wider gap (``LOAN_GAP``).  They take their room first: the hand is drawn at the hand card, side by side with them or one
        card under the next, as long as it still shows ``READABLE`` of each of its cards beside them; where it does not, at
        the largest size that does (since 2026-12-20 the hand card is not given up for a smaller whole one: 和牌桌上的对齐);
        where no size leaves it that much, as a long hand is drawn, down to ``LEAST``.
        Where more are on loan than the row holds even then, they stand closer together (``_loan_step``), never nearer than
        ``LEAST``."""
        measure, apart = hand_ui.HandView._measure, hand_ui.HandView._loan_step
        self.assertEqual((hand_ui.SHRUNK, hand_ui.LOAN_GAP, hand_ui.READABLE), (("hand", "small", "mid", "mini"), 16, 30))
        self.assertEqual([(count, width, kept, name, round(step, 2)) for (count, width, kept), (name, step) in (
            ((count, width, kept), measure(count, width, kept)) for count, width, kept in (
                (0, 482, 0), (1, 200, 0), (4, 482, 2), (4, 408, 2), (5, 408, 4), (4, 408, 4), (6, 408, 4), (8, 408, 0), (6, 550, 4), (4, 300, 4),
                (1, 482, 1), (2, 200, 2), (12, 200, 0), (10, 200, 4), (6, 482, 4), (7, 482, 3), (7, 436, 3), (9, 436, 2), (6, 598, 4)))], [
            (0, 482, 0, "hand", 104.0), (1, 200, 0, "hand", 104.0), (4, 482, 2, "hand", 104.0), (4, 408, 2, "hand", 68.0),
            (5, 408, 4, "mini", 52.0), (4, 408, 4, "small", 92.0), (6, 408, 4, "mini", 52.0), (8, 408, 0, "hand", 41.71),
            (6, 550, 4, "mid", 84.0), (4, 300, 4, "mini", 52.0), (1, 482, 1, "hand", 104.0), (2, 200, 2, "mid", 84.0),
            (12, 200, 0, "hand", 7.64), (10, 200, 4, "mini", 4.0), (6, 482, 4, "mid", 34.0), (7, 482, 3, "mid", 39.33),
            (7, 436, 3, "mini", 52.0), (9, 436, 2, "mini", 42.0), (6, 598, 4, "hand", 50.0)])
        self.assertEqual([(args, round(apart(*args), 6)) for args in (
            (0, 482, 0, 104), (2, 482, 224, 104), (4, 482, 224, 104), (2, 436, 204, 52), (8, 436, 0, 52), (8, 482, 0, 52), (9, 482, 68, 52),
            (9, 436, 68, 52), (7, 482, 0, 52), (1, 300, 0, 84))], [
            ((0, 482, 0, 104), 104.0), ((2, 482, 224, 104), 104.0), ((4, 482, 224, 104), 47.333333), ((2, 436, 204, 52), 52.0),
            ((8, 436, 0, 52), 52.0), ((8, 482, 0, 52), 52.0), ((9, 482, 68, 52), 43.75), ((9, 436, 68, 52), 38.0),
            ((7, 482, 0, 52), 52.0), ((1, 300, 0, 84), 84.0)])
        for count in range(0, 15):
            for width in (200, 300, 408, 436, 482, 550, 680):
                for kept in range(0, min(count, 6) + 1):
                    name, step = measure(count, width, kept)
                    room, plain = max(width, 200) - 2 * hand_ui.SIDE, count - kept
                    card = card_ui.SIZES[name][0]
                    before = (plain - 1) * step + card + hand_ui.LOAN_GAP if plain else 0
                    distance, where = apart(kept, width, before, card), (count, width, kept)
                    # the cards on loan stand closer together than a card's gap only at the least size
                    if distance < card + hand_ui.GAP:
                        self.assertEqual(name, hand_ui.SHRUNK[-1], where)
                    # the hand shows READABLE of each of its cards, save where no size leaves it that much; never less than LEAST
                    if kept and plain > 1:
                        self.assertGreaterEqual(step, hand_ui.LEAST, where)
                        if step < hand_ui.READABLE:
                            self.assertFalse(any((plain - 1) * hand_ui.READABLE + card_ui.SIZES[size][0] <= room - (
                                kept * card_ui.SIZES[size][0] + (kept - 1) * hand_ui.GAP + hand_ui.LOAN_GAP) for size in hand_ui.SHRUNK), where)


class TableChoiceTests(unittest.TestCase):
    """How the table chooses where the seats stand (``ui/table_view.py``), for one to eight seats besides mine: since 2026-12-20
    as broad cards round the stage where the table has the room (the user's UI kit), else as before."""

    ROOMS = ((880, 446, True), (1070, 446, True), (996, 348, False), (806, 348, False), (834, 268, False), (948, 494, True),
             (1174, 494, True), (1074, 358, False))
    """The table as it is at the sizes the lobby's main area has -- in a game: 1136 × 772 with the log open and shut, 1062 × 640 with it
    shut and open, 900 × 560, 1240 × 820 with it open and shut, and 1366 × 650 -- and whether the page is tall enough for the wide card
    there (its third number: the stage keeps room for that card, ``stage_least``), as a probe found it (tmp/probe_rooms_c.py)."""
    S, C = seat_ui.STANDARD, seat_ui.COMPACT
    A, B = view_ui.AROUND, view_ui.broad
    CHOSEN = {1: [(A, B(150)), (A, B(150)), (A, B(86)), (A, B(86)), (A, B(80)), (A, B(176)), (A, B(176)), (A, B(96))],
              2: [(A, B(150)), (A, B(150)), (A, B(86)), (A, B(86)), (A, B(80)), (A, B(176)), (A, B(176)), (A, B(96))],
              3: [(A, B(150)), (A, B(150)), (A, B(86)), (A, B(86)), (A, B(80)), (A, B(176)), (A, B(176)), (A, B(96))],
              4: [(A, B(126)), (A, B(150)), (A, B(86)), (A, B(86)), (A, B(80)), (A, B(148)), (A, B(176)), (A, B(96))],
              5: [(A, B(120)), (A, B(150)), (A, B(86)), (A, B(83)), (A, B(80)), (A, B(148)), (A, B(176)), (A, B(96))],
              6: [(A, B(120)), (A, B(125)), (A, B(86)), (A, B(83)), (A, B(66)), (A, B(141)), (A, B(141)), (A, B(96))],
              7: [(A, B(120)), (A, B(125)), (A, B(86)), (A, B(83)), (A, B(66)), (A, B(141)), (A, B(141)), (A, B(96))],
              8: [("top", C), (A, B(99)), (A, B(81)), ("columns", C), ("columns", C), (A, B(69)), (A, B(125)), (A, B(96))]}
    """What was found by a probe of 2026-12-20.  (``A``, ``B(n)``: the horseshoe of broad cards, with the portrait ``n`` -- the user's
    UI kit of that day; the ways that came before it stay for the tables that have not the room for the least of those.  Since the
    stage keeps room under the top row for the card the hand draws (``stage_least``, 2026-12-20) the portrait is the smaller
    where the table is the shorter: 150, not 176, at 1136 × 772 on a page tall enough for the wide card, and 86 at 1062 × 640.)"""

    def test_the_layout_of_one_to_eight_seats_by_the_room_there_is(self):
        for count, chosen in self.CHOSEN.items():
            for room, (how, kind) in zip(self.ROOMS, chosen):
                self.assertEqual(view_ui.TableView._choose(count, *room), (how, kind), (count, room))

    def test_the_stage_keeps_room_under_the_top_row_for_the_card_the_hand_draws(self):
        """How much of the table the horseshoe leaves the stage under the top row (``stage_least``; the user's word of 2026-12-20, 牌桌上的牌
        … 大小合适，但己方手牌中的则明显偏小，和牌桌上的对齐): room for the wide card on a page tall enough for it, else for the hand's own
        card; where either would leave less than the least broad card, room for the middle card, and where even that would, the least a
        stage is drawn whole.  A table one pixel taller turns from one to the next; the stage's own rule (``Stage._size``) draws the card
        that room was left for."""
        self.assertEqual((view_ui.STAGE_ROOM, view_ui.STAGE_WIDE, view_ui.STAGE_HAND), (90, 270, 236))
        self.assertEqual(view_ui.STAGE_HAND, card_ui.SIZES["stage"][1] + view_ui.STAGE_ROOM)
        self.assertEqual([view_ui.stage_least(tall, False) for tall in (268, 308, 325, 326, 348, 446, 754)], [162, 208, 208, 236, 236, 236, 236])
        self.assertEqual([view_ui.stage_least(tall, True) for tall in (268, 321, 325, 326, 358, 359, 360, 446, 754)],
                         [162, 208, 208, 236, 236, 236, 270, 270, 270])
        # so the stage's card is the hand's wherever the table has the room for the least broad card: the wide card on a page tall
        # enough for it, the hand's own on any other
        for tall, card, rooms in ((True, "wide", ((1628, 754), (1074, 442), (880, 446), (948, 494), (1000, 405))),
                                  (False, "stage", ((1628, 754), (1074, 442), (880, 446), (948, 494), (996, 348), (1000, 428), (1074, 358),
                                                    (1174, 326)))):
            for count in range(1, 8):
                for width, height in rooms:
                    how, kind = view_ui.TableView._choose(count, width, height, tall)
                    self.assertEqual((how, kind.across), (view_ui.AROUND, min(kind.across, view_ui.BROAD_MOST)), (count, width, height, tall))
                    stage = height - kind.across - view_ui.BROAD_DOWN - view_ui.GAP
                    self.assertGreaterEqual(stage, view_ui.SIZES[card][1] + view_ui.STAGE_ROOM, (count, width, height, tall))
        # and on a table that has not the room for the hand's card beside the least broad card, the stage has room for the middle
        # card; on one that has not the room for that either, the least a stage is drawn whole (what a probe printed: 162 up to
        # 297, 208 from 298, 236 from 326)
        self.assertEqual([view_ui.stage_least(tall, False) for tall in (289, 297, 298, 325, 326)], [162, 162, 208, 208, 236])
        self.assertEqual([view_ui.TableView._choose(4, 1074, tall, False)[1].across for tall in (289, 298, 325, 326)],
                         [tall - view_ui.GAP - view_ui.stage_least(tall, False) - view_ui.BROAD_DOWN for tall in (289, 298, 325, 326)])


class ManySeatsTests(T.PageCase):
    """Models made by hand with five to eight seats besides mine -- more than a game of the rules has -- on the page at the
    sizes the lobby's main area has: the cards of the seats are laid as ``_choose`` says, whole inside the table and off the
    stage, whatever the number.  (2026-12-12: with seven or more the page raised an error instead.)"""

    def model(self, others: int) -> dict:
        base = json.loads(json.dumps(sample_views.stored()["play"]))
        mine = next(seat for seat in base["seats"] if seat["me"])
        theirs = [seat for seat in base["seats"] if not seat["me"]]
        seats = []
        for index in range(others):
            seat = json.loads(json.dumps(theirs[index % len(theirs)]))     # copies of the other seats, named anew
            seat["id"], seat["order"] = f"X{index + 1}", index + 1
            seats.append(seat)
        base["seats"] = [mine] + seats
        base["me"] = mine["id"]
        return base

    def test_five_to_eight_seats_are_laid_out_and_none_stands_outside_the_table(self):
        page, view = self.page, None
        for others in (5, 6, 7, 8):
            model = self.model(others)
            for size in ((1240, 820), (1136, 716), (1062, 584), (900, 560)):
                page.resize(*size)
                APP.processEvents()
                page.present(model)
                T.settle()
                view = page.table_view
                where = (others, size)
                plates = view.plates()
                self.assertEqual([plate.seat()["order"] for plate in plates], list(range(1, others + 1)), where)
                how, kind = view_ui.TableView._choose(others, view.width(), view.height(), view._wide)
                specs = ({plate.spec() for plate in plates} if how == view_ui.AROUND
                         else {plate.spec() == seat_ui.spec_of(kind) for plate in plates})
                self.assertEqual((view.layout_name(), specs, {plate.kind() for plate in plates}),
                                 (how, {kind} if how == view_ui.AROUND else {True}, {seat_ui.BROAD if how == view_ui.AROUND else kind}), where)
                self.assertTrue(all(view.rect().contains(plate.geometry()) for plate in plates), (where, [plate.geometry() for plate in plates]))
                self.assertTrue(all(not plate.geometry().intersects(view._stage.geometry()) for plate in plates), (where, view._stage.geometry()))
                self.assertTrue(view.rect().contains(view._piles.geometry()), (where, view._piles.geometry()))
                self.assertGreater(view._stage.width(), 0)
                # no card smaller than the least of its kind: the compact one (108 x 108) among the ways that came before
                # 2026-12-20, a broad card with the least portrait on the horseshoe (ui/table_view.py, ``BROAD_LEAST``)
                least = (seat_ui.size_of(view_ui.broad(view_ui.BROAD_LEAST)) if how == view_ui.AROUND
                         else seat_ui.size_of(seat_ui.COMPACT))
                self.assertGreaterEqual(min(plate.geometry().height() for plate in plates), least.height(), where)
                self.assertGreaterEqual(min(plate.geometry().width() for plate in plates), least.width(), where)


class SeatCardTests(unittest.TestCase):
    """A seat's card (``ui/seat.py``): two kinds -- the standard card 140 × 176 and the compact one 108 × 108 -- each with its
    room of three pixels round it on the page; and, since 2026-12-20, the broad card, made for the room there is."""

    def test_the_broad_card_has_its_portrait_at_the_left_and_its_rows_beside_it(self):
        """The broad card (2026-12-20, the user's UI kit: 角色区域使用横向信息卡片): made for the room there is (``broad``) -- a square
        portrait at the left and the name, the vigour and the equipment in a column 136 wide beside it, the whole card's drawing laid
        another way (``rows_of``; ``across`` of the measures says it is a broad card).  The card is ``BROAD_FRAME`` wider and 12 taller
        than its portrait; its rows fill the portrait's height less a lead of 8 -- a quarter for the name, a fifth for the vigour, the
        rest for two rows of equipment --; what is written in them grows with the portrait, no smaller than on the compact card and no
        larger than on a card twice the standard one; a chip of equipment stands a pixel within its cell and is never taller than 30.
        A plate of a broad card is as large as its card and its room, says it is the broad one, and takes another kind after."""
        least, whole, most = seat_ui.broad(64), seat_ui.broad(92), seat_ui.broad(176)
        self.assertEqual((seat_ui.BROAD, seat_ui.BROAD_LEAD, seat_ui.BROAD_SIDE, seat_ui.BROAD_FRAME, seat_ui.BROAD_CHIP), ("broad", 8, 136, 156, 30))
        self.assertEqual([(spec.width, spec.height, spec.portrait, spec.across, spec.edge, spec.equip_rows, spec.equip_named, spec.radius)
                          for spec in (least, whole, most)],
                         [(220, 76, 64, 64, 6, 2, True, 10), (248, 104, 92, 92, 6, 2, True, 10), (332, 188, 176, 176, 6, 2, True, 10)])
        self.assertEqual([(spec.name, spec.name_row, spec.vigour_row, spec.dot, spec.dot_step, spec.equip_row, spec.badge, spec.badge_px,
                           spec.chip, spec.chip_px, spec.judge) for spec in (least, whole, most)],
                         [(14, 14, 11, 9, 12, 15, 15, 10, 11, 9, 12), (17, 21, 17, 10, 13, 23, 18, 12, 13, 10, 15), (22, 42, 34, 16, 20, 46, 22, 13, 15, 11, 18)])
        # the cards that came before have no ``across``: their rows stand under the portrait, as wide as the card
        self.assertEqual([spec.across for spec in seat_ui.SPECS.values()], [0, 0])
        self.assertEqual({name: box.getRect() for name, box in seat_ui.rows_of(whole).items()},
                         {"portrait": (6.0, 6.0, 92.0, 92.0), "name": (106.0, 6.0, 136.0, 21.0), "vigour": (106.0, 27.0, 136.0, 17.0),
                          "equip": (106.0, 44.0, 136.0, 46.0)})
        self.assertEqual([cell.getRect() for cell in seat_ui.equip_cells(whole)],
                         [(106.0, 44.0, 66.0, 23.0), (176.0, 44.0, 66.0, 23.0), (106.0, 67.0, 66.0, 23.0), (176.0, 67.0, 66.0, 23.0)])
        self.assertEqual([seat_ui.equip_chip(cell, least).getRect() for cell in seat_ui.equip_cells(least)[:1]], [(78.0, 32.0, 66.0, 13.0)])
        # a cell 46 tall: the chip 28, in the middle of it, with 9 over and under
        self.assertEqual([seat_ui.equip_chip(cell, most).getRect() for cell in seat_ui.equip_cells(most)],
                         [(190.0, 91.0, 66.0, 28.0), (260.0, 91.0, 66.0, 28.0), (190.0, 137.0, 66.0, 28.0), (260.0, 137.0, 66.0, 28.0)])
        self.assertEqual([(seat_ui.size_of(spec).width(), seat_ui.size_of(spec).height()) for spec in (least, whole, most)],
                         [(226, 82), (254, 110), (338, 194)])
        self.assertEqual((seat_ui.spec_of(seat_ui.COMPACT) is seat_ui.SPECS[seat_ui.COMPACT], seat_ui.spec_of(whole) is whole), (True, True))
        plate = seat_ui.SeatPlate(kind=whole)
        try:
            self.assertEqual((plate.kind(), plate.spec() is whole, plate.card_size().width(), plate.card_size().height(),
                              plate.rows()["name"].getRect()), (seat_ui.BROAD, True, 254, 110, (109.0, 9.0, 136.0, 21.0)))
            plate.set_kind(seat_ui.COMPACT)
            self.assertEqual((plate.kind(), plate.card_size().width(), plate.card_size().height()), (seat_ui.COMPACT, 114, 114))
            plate.set_kind(most)
            self.assertEqual((plate.kind(), plate.card_size().width(), plate.card_size().height()), (seat_ui.BROAD, 338, 194))
        finally:
            plate.deleteLater()

    def test_the_two_kinds_of_card_and_their_rows(self):
        standard, compact = seat_ui.SPECS[seat_ui.STANDARD], seat_ui.SPECS[seat_ui.COMPACT]
        self.assertEqual(sorted(seat_ui.SPECS), ["compact", "standard"])
        self.assertEqual([(seat_ui.size_of(kind).width(), seat_ui.size_of(kind).height()) for kind in (seat_ui.STANDARD, seat_ui.COMPACT)],
                         [(146, 182), (114, 114)])
        self.assertEqual((seat_ui.WIDTH, seat_ui.HEIGHT, seat_ui.PAD), (146, 182, 3))
        self.assertEqual({name: box.getRect() for name, box in seat_ui.rows_of(standard).items()},
                         {"portrait": (6.0, 6.0, 128.0, 88.0), "name": (6.0, 94.0, 128.0, 20.0), "vigour": (6.0, 114.0, 128.0, 18.0), "equip": (6.0, 132.0, 128.0, 36.0)})
        self.assertEqual({name: box.getRect() for name, box in seat_ui.rows_of(compact).items()},
                         {"portrait": (4.0, 4.0, 100.0, 52.0), "name": (4.0, 56.0, 100.0, 18.0), "vigour": (4.0, 74.0, 100.0, 16.0), "equip": (4.0, 90.0, 100.0, 14.0)})
        self.assertEqual([cell.getRect() for cell in seat_ui.equip_cells(standard)],
                         [(6.0, 132.0, 62.0, 18.0), (72.0, 132.0, 62.0, 18.0), (6.0, 150.0, 62.0, 18.0), (72.0, 150.0, 62.0, 18.0)])
        self.assertEqual([cell.getRect() for cell in seat_ui.equip_cells(compact)],
                         [(4.0, 90.0, 23.5, 14.0), (29.5, 90.0, 23.5, 14.0), (55.0, 90.0, 23.5, 14.0), (80.5, 90.0, 23.5, 14.0)])
        for spec in seat_ui.SPECS.values():               # the rows follow one another without a gap and stay on the card
            rows = list(seat_ui.rows_of(spec).values())
            self.assertTrue(all(over.bottom() == under.top() for over, under in zip(rows, rows[1:])), spec)
            self.assertTrue(all(box.right() <= spec.width and box.bottom() <= spec.height for box in rows), spec)
            self.assertTrue(all(cell.bottom() <= rows[-1].bottom() and cell.right() <= spec.width for cell in seat_ui.equip_cells(spec)), spec)


class EquipChipTests(T.PageCase):
    """The chip of a card a seat has equipped (``ui/seat.py``; 2026-12-12, the first verification of the redesign): a name
    of four letters -- four of the cards of the equipment -- is written whole on the standard card, for the chip is as
    wide as its cell, its rank stands in 9 px and the name in 10 (until then 诸葛连弩 came out as 诸葛…); one of five
    letters does not fit at any size that reads and is cut short, the tool tip saying it."""

    EQUIPMENT = ("武器", "防具", "+1 马", "-1 马")

    def test_a_card_equipped_is_named_whole_up_to_four_letters_and_cut_short_at_five(self):
        standard, compact = seat_ui.SPECS[seat_ui.STANDARD], seat_ui.SPECS[seat_ui.COMPACT]
        self.assertEqual([seat_ui.equip_chip(cell, spec).getRect() for cell, spec in
                          zip(seat_ui.equip_cells(standard)[:2] + seat_ui.equip_cells(compact)[:2], [standard, standard, compact, compact])],
                         [(6.0, 133.0, 62.0, 16.0), (72.0, 133.0, 62.0, 16.0), (5.0, 91.0, 21.5, 12.0), (30.5, 91.0, 21.5, 12.0)])
        self.assertEqual((seat_ui.CHIP_LEAD, seat_ui.EQUIP_FONT, seat_ui.EQUIP_RANK_FONT, seat_ui.BARE_RANK_FONT, seat_ui.LONG_FONTS), (2, 11, 9, 10, (10, 9)))
        self.assertEqual([seat_ui.equip_font(name) for name in ("的卢", "寒冰剑", "诸葛连弩", "雌雄双股剑", "一二三四五六")], [11, 11, 10, 9, 9])
        made = json.loads(json.dumps(sample_views.stored()["play"]))
        mine = next(seat for seat in made["seats"] if seat["me"])
        theme = presenter.Theme.load()
        equipment = [view for view in (presenter.card_view(card_id, theme) for card_id in sorted(card_data.CARD_BY_ID))
                     if view is not None and view.get("tag") in self.EQUIPMENT]
        self.assertEqual((len(equipment), sorted({len(view["name"]) for view in equipment})), (25, [2, 3, 4, 5]))
        page = self.page
        chip = seat_ui.equip_chip(seat_ui.equip_cells(standard)[0], standard).center().toPoint()      # the weapon's chip
        for view in equipment:
            mine["slots"][0]["card"] = json.loads(json.dumps(view))
            page.present(made)
            T.settle()
            said = T.painted(page.my_plate, seat_ui)
            # the painter's words in their order: kingdom, role, name, cards held, then for the card of the first slot its
            # rank and what is written of its name
            # the name is written whole while it fits the chip (the rebuilt theme font of 2026-12-23 now fits a
            # five-letter one); the tool tip carries the whole word either way
            self.assertEqual((said[4], view["name"].startswith(said[5])), (view["rank"], True),
                             (view["name"], said))
            self.assertEqual(page.my_plate._tip_at(chip).startswith("武器：" + view["name"]), True, view["name"])   # the chip is the weapon's slot


class LogKeysTests(T.PageCase):
    """The keys of the log (2026-12-12, found when the web page was held to the desktop one): the log's own key that shuts it
    tells the page, which keeps the choice -- until then the page went on keeping "open" while the log stood shut --; the key
    of the top bar turns the log over from the state shown, where nothing was kept: open on a page 1100 wide or wider, shut
    under that; and the head of a turn in the log is the same line on both pages."""

    def state(self) -> tuple:
        page = self.page
        return (page.log_open(), page._log_choice, page.top_bar.btn_log.isChecked(), page.log.width(), page.width())

    def test_the_keys_of_the_log_and_the_choice_that_is_kept(self):
        page = self.page
        self.start(**T.FIVE)
        T.turn(lambda: page.model()["request"] is not None, limit=120)
        self.assertEqual(self.state(), (True, None, True, 260, 1240))      # nothing kept: open on a page this wide
        self.assertIn("第 1 回合  孙权", page.log.text().splitlines())    # two spaces, as the web page shows them (its first is no-break)
        page.log.btn_shut.click()
        self.assertEqual(self.state(), (False, False, False, 34, 1240))
        self.assertTrue(page.log.btn_open.isVisible())
        page.log.btn_open.click()
        self.assertEqual(self.state(), (True, True, True, 260, 1240))
        page._log_choice = None
        page._fit_log()
        page.top_bar.btn_log.click()                                          # the key turns it over from the state shown
        self.assertEqual(self.state(), (False, False, False, 34, 1240))
        page.top_bar.btn_log.click()
        self.assertEqual(self.state(), (True, True, True, 260, 1240))
        page._log_choice = None
        page.resize(1000, 700)
        APP.processEvents()
        page._fit_log()
        self.assertEqual(self.state(), (False, None, False, 34, 1000))
        page.top_bar.btn_log.click()
        self.assertEqual(self.state(), (True, True, True, 224, 1000))


class PageAtOnceTests(T.PageCase):
    """The page says its least size and lays itself out as soon as a model is put on it, without a turn of the event loop
    (2026-12-12: until then the page stayed a line short of what the hint over the hand needed until the loop came round, and
    so did the game's part of the page)."""

    def test_the_page_is_taller_at_once_while_the_red_line_is_shown(self):
        page, bar = self.page, self.page.action_bar
        page.resize(900, 560)
        APP.processEvents()
        page.present(json.loads(json.dumps(sample_views.stored()["play"])))
        APP.processEvents()
        before = page.minimumHeight()

        def state():
            return (page.minimumHeight(), page.minimumSizeHint().height(), bar.minimumHeight(), page.console.geometry().getRect(),
                    page.table_view.geometry().getRect())

        low = state()
        bar.note("这一步不行：" + "原因说得很长，" * 20)
        at_once = state()                                                       # said and laid out before the loop turns
        self.assertGreater(at_once[0], before)
        self.assertEqual(at_once[:2], (at_once[0], at_once[0]))                 # the page says as much as it asks
        self.assertGreater(at_once[2], low[2])                                  # the hint is taller, the console with it, and the table shorter
        self.assertGreater(at_once[3][3], low[3][3])
        self.assertLess(at_once[4][3], low[4][3])
        T.settle()
        settled = state()
        self.assertEqual(settled[:4], at_once[:4])                 # the page, the bar and the console stood as they were said
        self.assertLessEqual(settled[4][3], at_once[4][3])         # the table gave way, a hair more at most
        bar.note("")
        T.settle()
        self.assertEqual(page.minimumHeight(), before)

    def test_a_model_is_laid_out_before_the_event_loop_turns(self):
        """With a tray over the table (五谷丰登), laid out at once with the rest.  (Until 2026-12-12 the sample of 弃牌 stood
        here: since that day a prompt whose cards are all the person's own opens no tray -- it is answered in the hand.)"""
        page = self.page
        page.resize(1136, 716)
        APP.processEvents()
        harvest = T.stopped(dict(mode="duel", difficulty="medium", hero="caocao", seed=20261201), "harvest_pick",
                            where=lambda model: len(model["request"]["options"]) < len(model["request"]["pool"]))[1]
        page.present(json.loads(json.dumps(harvest)))

        def laid():
            return (page.console.geometry(), page.table_view.geometry(), page.hand.geometry(), page.keys.x(), page.tray.geometry(), page.log.geometry())

        at_once = laid()
        T.settle()
        self.assertEqual(laid(), at_once)
        self.assertTrue(page.tray.isVisible())


class MotionTests(unittest.TestCase):
    """The motion of the page (the user's review of 2026-12-11, 七): a card used flies from the hand to the stage and a line runs
    from there to the seat it is for; a card a seat put on goes on from the stage to that seat's card; and nothing of it while
    the pauses are not real (a test's page).  How it looks is seen in pictures; here only that it is on the page while it
    goes and gone when it is over."""

    def setUp(self):
        self.room = Path(tempfile.mkdtemp(prefix="shark_motion_"))
        self.addCleanup(shutil.rmtree, self.room, ignore_errors=True)
        self.play = json.loads(json.dumps(sample_views.stored()["play"]))
        me = self.play["me"]
        self.target = next(seat for seat in self.play["seats"] if not seat["me"])
        self.card = dict(self.play["hand"][1])

    def used(self) -> dict:
        model = json.loads(json.dumps(self.play))
        model["stage"] = {"kind": "use", "text": "", "actor": model["me"], "cards": [dict(self.card)], "targets": [self.target["id"]],
                          "damage": False, "name": None, "line": ""}
        return model

    def equipped(self) -> dict:
        model = json.loads(json.dumps(self.play))          # the pause after: nothing in particular is shown
        holder = next(seat for seat in model["seats"] if seat["id"] == self.target["id"])
        holder["equips"] = holder["equips"] + [dict(self.card)]
        next(slot for slot in holder["slots"] if slot["card"] is None)["card"] = dict(self.card)
        return model

    def page(self, pace) -> T.SharkPage:
        page = T.SharkPage(settings={"pool": "standard"}, data_dir=self.room / "data", pace=pace)
        page.resize(1240, 820)
        page.show()
        page._use_speed(4)
        page.present(json.loads(json.dumps(self.play)))
        QTest.qWait(80)
        self.addCleanup(page.shutdown)
        return page

    @staticmethod
    def flying(page) -> list:
        """The faces in flight on the page: labels the size of a card of the stage."""
        return [child for child in page.game.children() if isinstance(child, QLabel) and child.graphicsEffect() is not None]

    @staticmethod
    def trails(page) -> list:
        return [child for child in page.game.children() if isinstance(child, fx_ui._Trail)]

    def test_nothing_moves_while_the_pauses_are_not_real(self):
        page = self.page(lambda kind: 1)
        for model in (self.used(), self.equipped()):
            page.present(model)
            QTest.qWait(60)
        self.assertEqual((page.fx.running(), self.flying(page), self.trails(page)), (0, [], []))

    def test_a_card_used_flies_to_the_stage_and_a_line_runs_from_there_to_its_target(self):
        with mock.patch.object(fx_ui, "FLY_MS", 20), mock.patch.object(fx_ui, "TRAIL_MS", 6000):
            page = self.page(pacing.Pacer())
            page.present(self.used())
            QTest.qWait(180)
            self.assertGreaterEqual(page.fx.running(), 1)
            self.assertEqual(len(self.trails(page)), 1)
            T.turn(lambda: not page.fx.running(), limit=20)
            self.assertEqual((self.trails(page), self.flying(page)), ([], []))

    def test_a_way_is_run_by_a_comet_and_lights_the_card_it_is_run_to(self):
        """2026-12-20, the user's word: the trail was right -- 做得更加酷炫一点，比如有点粒子特效.  The way is RUN: while a card takes to
        come to the stage the line grows from the card of the seat that played towards the seat it is for, a comet at its
        head; arrived, the card of that seat is lit for a moment by an overlay of its own -- hidden until the way has been run
        to it.  Both are gone when the way has gone.  (How it looks is seen in pictures: here only that each is on the page
        while it goes, the lighting not before its time.)"""
        lit = lambda page: [child for child in page.game.children() if isinstance(child, fx_ui._Flash)]     # noqa: E731
        with mock.patch.object(fx_ui, "FLY_MS", 400), mock.patch.object(fx_ui, "TRAIL_MS", 900), \
                mock.patch.object(fx_ui, "FLASH_MS", 900):
            page = self.page(pacing.Pacer())
            page._use_speed(1)                                 # the times below are at 1x
            page.present(self.used())
            QTest.qWait(120)                                   # the card is still on its way to the stage
            self.assertEqual(len(self.trails(page)), 1)
            self.assertEqual((len(lit(page)), lit(page)[0].isHidden()), (1, True))     # nothing is lit before the way arrives
            QTest.qWait(450)                                   # the way has been run (400): the card of the seat is lit
            self.assertEqual(len(lit(page)), 1)
            self.assertFalse(lit(page)[0].isHidden())
            self.assertGreaterEqual(page.fx.running(), 2, page.fx.running())
            T.turn(lambda: not page.fx.running(), limit=5)
            self.assertEqual((self.trails(page), lit(page), self.flying(page)), ([], [], []))

    def test_a_card_a_seat_put_on_goes_on_from_the_stage_to_that_seat_s_card(self):
        with mock.patch.object(fx_ui, "FLY_MS", 2400):
            page = self.page(pacing.Pacer())
            page.present(self.used())
            QTest.qWait(180)
            self.assertGreaterEqual(len(self.flying(page)), 1)                # the card on its way to the stage
            self.assertTrue(all(label.size() == QSize(128, 180) for label in self.flying(page)), [label.size() for label in self.flying(page)])
            page.present(self.equipped())
            QTest.qWait(180)
            self.assertGreaterEqual(len(self.flying(page)), 2)                # ... and one on its way from there to the seat
            T.turn(lambda: not page.fx.running(), limit=30)
            QTest.qWait(50)
            self.assertEqual((page.fx.running(), self.flying(page), self.trails(page)), (0, [], []))

    @staticmethod
    def _flush() -> None:
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_a_glide_ends_when_its_card_is_let_go_and_later_motions_do_not_read_it(self):
        """Regression for PENDING 76 (2026-12-12): before the fix, Fx._run kept the target widget in a dynamic property of
        the animation and read every running motion's property when the next motion began, reading freed memory once a
        gliding card of the hand was destroyed."""
        with mock.patch.object(fx_ui, "LIFT_MS", 60000):
            page = self.page(pacing.Pacer())
            page.fx.stop()
            self._flush()
            sha = self.play["hand"][-1]["id"]
            face = page.hand.face(sha)
            page.fx.move(face, face.pos() + QPoint(0, -10))
            self.assertEqual((page.fx.running(), page.fx.targets()), (1, (face,)))
            model = json.loads(json.dumps(self.play))
            model["hand"] = [card for card in model["hand"] if card["id"] != sha]
            page.present(model)
            self._flush()
            self.assertTrue(sip.isdeleted(face))
            remaining = tuple(page.hand.face(card["id"]) for card in model["hand"])
            self.assertNotIn(face, page.fx.targets())
            # the targets are the held faces the hand glides: at this hand's size the first stands still
            self.assertTrue(set(page.fx.targets()) <= set(remaining))
            self.assertTrue(all(not sip.isdeleted(one) for one in page.fx.targets() if one is not None))
            plate = page.table_view.plate(self.target["id"])
            page.fx.number(plate, "-1", "danger")
            self.assertEqual(page.fx.running(), len(page.fx.targets()))
            self.assertIsNone(page.fx.targets()[-1])
            page.fx.stop()
            self._flush()
            self.assertEqual((page.fx.running(), page.fx.targets()), (0, ()))

    def test_the_overlay_of_a_turning_card_goes_when_its_card_is_destroyed(self):
        """A turning card's overlay is taken off the page as soon as the card it stood over goes."""
        with mock.patch.object(fx_ui, "TURN_MS", 60000):
            page = self.page(pacing.Pacer())
            # a judgement turns in (the play sample's stage shows the cue of the draw since 2026-12-18, and that
            # turns nothing): a card NEW to the stage, that the page has not shown there before
            model = json.loads(json.dumps(self.play))
            fresh_card = model["hand"][-1]                      # a card of the hand: never one the stage already showed
            model["stage"] = dict(model["stage"], kind="judgement", cards=[dict(fresh_card)])
            page.present(model)
            self._flush()
            stage = page.table_view.stage()
            face = stage.shown(stage.cards()[0]["id"])
            # the card turns in; a flight of it from the hand to the stage runs besides (the model came from my hand)
            self.assertEqual(len(page.game.findChildren(fx_ui._Turning)), 1)
            self.assertIn(face, page.fx.targets())
            face.hide()
            face.setParent(None)
            face.deleteLater()
            self._flush()
            self.assertTrue(sip.isdeleted(face))
            QTest.qWait(200)                                 # the flight that brought the card takes its 55 ms and goes
            self._flush()
            self.assertEqual((page.fx.running(), page.fx.targets(), page.game.findChildren(fx_ui._Turning)), (0, (), []))

    def test_no_more_than_cap_motions_go_at_one_time_and_oldest_are_taken_back(self):
        """When more than fx.CAP motions are started at once, the oldest are ended and their labels removed."""
        with mock.patch.object(fx_ui, "FLOAT_MS", 60000):
            page = self.page(pacing.Pacer())
            page.fx.stop()
            self._flush()
            plate = page.table_view.plate(self.target["id"])
            host = plate.parentWidget()
            for index in range(fx_ui.CAP + 5):
                page.fx.number(plate, f"-{index + 1}", "danger")
            self._flush()
            floating = [child for child in host.children() if isinstance(child, QLabel) and child.graphicsEffect() is not None]
            self.assertEqual((page.fx.running(), len(floating)), (fx_ui.CAP, fx_ui.CAP))
            page.fx.stop()
            self._flush()
            floating = [child for child in host.children() if isinstance(child, QLabel) and child.graphicsEffect() is not None]
            self.assertEqual((page.fx.running(), page.fx.targets(), floating), (0, (), []))

    def test_whole_games_with_every_pause_at_zero_finish_under_the_cap_and_leave_nothing_behind(self):
        """The lobby test's zero-pause pacing (every hold patched to 0) finishes whole games in both pools with at most
        fx.CAP motions going at once and nothing left behind once stopped."""
        for setup in (dict(T.FIVE), dict(T.FIVE, pool="wild", hero="", identity="", seed=T.BASE_SEED + 1)):
            patchers = [mock.patch.object(pacing, name, {kind: 0 for kind in pacing.HOLD_MS} if name == "HOLD_MS" else 0)
                        for name in ("HOLD_MS", "UNKNOWN_HOLD_MS", "SPECTATE_MS", "AUTO_MS")]
            for patcher in patchers:
                patcher.start()
            try:
                page = T.SharkPage(settings={"pool": setup["pool"]}, data_dir=self.room / ("zero_" + setup["pool"]), pace=pacing.Pacer())
                page.resize(1240, 820)
                page.show()
                self.addCleanup(page.shutdown)
                panel = page.setup_panel
                panel.select({key: setup[key] for key in ("mode", "difficulty", "hero", "identity", "pool")})
                panel.seed.setText(str(setup["seed"]))
                panel.btn_start.click()
                page.top_bar.btn_auto.click()
                peak, began = 0, time.monotonic()
                while page.model() is None or page.model()["result"] is None:
                    APP.processEvents()
                    peak = max(peak, page.fx.running())
                    if time.monotonic() - began > 120:
                        self.fail(f"{setup['pool']} game did not finish in 120 seconds")
                self.assertIsNotNone(page.model()["result"], setup["pool"])
                self.assertGreater(peak, 0, setup["pool"])
                self.assertLessEqual(peak, fx_ui.CAP, setup["pool"])
                page.fx.stop()
                T.settle()
                self._flush()
                self.assertEqual((page.fx.running(), page.fx.targets(), self.flying(page), self.trails(page)),
                                 (0, (), [], []), setup["pool"])
            finally:
                for patcher in patchers:
                    patcher.stop()


class SettledStageTests(unittest.TestCase):
    """The cards of a settlement that is done stand half-seen (2026-12-20, the user's word: 结算完成的牌淡出为半透明): after the
    engine's word that an action is over (``result``), after the discard, and through the draw that keeps them; and
    whenever the person's own play phase is waited for, whatever stands.  An exchange in progress -- a card used, an answer
    to it, a damage told in the middle of it, the harvest while its cards are picked -- stands whole.  Where anything moves
    on the page the change is a fade."""

    def setUp(self):
        self.room = Path(tempfile.mkdtemp(prefix="shark_settled_"))
        self.addCleanup(shutil.rmtree, self.room, ignore_errors=True)
        self.play = json.loads(json.dumps(sample_views.stored()["play"]))       # a play request whose stage shows a result

    def page(self, pace) -> T.SharkPage:
        page = T.SharkPage(settings={"pool": "standard"}, data_dir=self.room / "data", pace=pace)
        page.resize(1240, 820)
        page.show()
        self.addCleanup(page.shutdown)
        return page

    @staticmethod
    def model(kind: str, request: str) -> dict:
        model = json.loads(json.dumps(sample_views.stored()["play"]))
        model["stage"]["kind"] = kind
        model["request"]["kind"] = request
        return model

    @staticmethod
    def seen(page) -> tuple:
        """Whether the stage's cards are a settlement that is done, and how seen they are."""
        stage = page.table_view._stage
        return stage._settled, sorted({round(face.graphicsEffect().opacity(), 3) for face in stage._faces if not face.isHidden()})

    def test_the_kinds_after_which_the_cards_stand_half_seen(self):
        self.assertEqual(fx_ui.SETTLED, ("result", "draw", "discard"))
        self.assertEqual((fx_ui.SETTLED_OPACITY, fx_ui.SETTLE_MS), (0.45, 450))
        page = self.page(lambda kind: 1)                       # the pauses are not real: the state is there at once
        for kind in fx_ui.SETTLED:
            page.present(self.model(kind, "prompt"))
            T.settle()
            self.assertEqual(self.seen(page), (True, [0.45]), kind)
        for kind in ("play", "equip", "response", "negate", "rescue", "effect", "harvest", "damage", "judgement", "judgement_replace"):
            page.present(self.model(kind, "prompt"))
            T.settle()
            self.assertEqual(self.seen(page), (False, [1.0]), kind)
        # the person's own play phase is waited for: nothing is being resolved, whatever the stage shows
        page.present(self.model("play", "play"))
        T.settle()
        self.assertEqual(self.seen(page), (True, [0.45]))
        # a stage that shows nothing: nothing to see
        page.present(self.model("result", "prompt") | {"stage": dict(self.model("result", "prompt")["stage"], cards=[])})
        T.settle()
        self.assertEqual(self.seen(page), (True, []))

    def test_the_cards_fade_to_half_seen_where_anything_moves_on_the_page(self):
        page = self.page(pacing.Pacer())
        whole = self.model("response", "prompt")
        page.present(whole)
        T.settle()
        self.assertEqual(self.seen(page), (False, [1.0]))
        page.present(self.play)                                # the outcome: the same card, going half-seen
        QTest.qWait(120)
        settling, midway = self.seen(page)
        self.assertTrue(settling and all(fx_ui.SETTLED_OPACITY < value < 1.0 for value in midway), midway)
        T.turn(lambda: self.seen(page) == (True, [fx_ui.SETTLED_OPACITY]), limit=5)      # a fade, not a jump: it gets there
        page.present(whole)                                    # ... and comes back whole the same way when an answer stands
        QTest.qWait(120)
        self.assertTrue(all(fx_ui.SETTLED_OPACITY < value < 1.0 for value in self.seen(page)[1]), self.seen(page))
        T.turn(lambda: self.seen(page) == (False, [1.0]), limit=5)


class SpriteArtTests(unittest.TestCase):
    """The sprites the host keeps for the heroes the theme has no portrait of (2026-12-11: the heroes of the wild kingdom are
    named after Pokemon and their sprites stay in the assets of the host, out of this repository): the page reads a file of
    the directory it was told of, by a name it makes of the hero's id -- never anything else --, and gives the first frame of
    an animated one; on a seat's card a sprite stands whole in the window, where a portrait covers it."""

    def setUp(self):
        self.room = Path(tempfile.mkdtemp(prefix="shark_sprites_"))
        self.addCleanup(shutil.rmtree, self.room, ignore_errors=True)
        self.sprites = self.room / "pkm"
        self.sprites.mkdir()
        for name, picture in (("pikachu.gif", GIF), ("porygon-z.png", PNG), ("both.gif", GIF), ("both.png", PNG), ("Pikachu.png", PNG),
                              ("big.png", solid_png(100, 50, (0, 0, 255))), ("tall.png", solid_png(30, 90, (0, 255, 0))),
                              ("notes.txt", b"not a picture")):
            (self.sprites / name).write_bytes(picture)
        self.theme = presenter.Theme.load()
        self.art = art_ui.Art(self.theme, self.sprites)

    @staticmethod
    def described(picture):
        if picture is None:
            return None
        image = picture.toImage()
        return (image.width(), image.height(), image.pixelColor(0, 0).name())

    def test_a_sprite_is_read_by_the_name_the_page_makes_and_nothing_else_is(self):
        art = self.art
        self.assertEqual((art_ui.SPRITE, art_ui.SPRITE_FILES), ("sprite:", (".gif", ".png", ".jpg", ".webp")))
        self.assertEqual(self.described(art.picture("sprite:pikachu")), (1, 1, "#ff0000"))      # the first frame of an animated one
        self.assertEqual(self.described(art.picture("sprite:porygon-z")), (2, 1, "#00ff00"))
        self.assertEqual(self.described(art.picture("sprite:both")), (1, 1, "#ff0000"))         # a file of an earlier sort comes first
        for name in ("porygonz", "Pikachu", "mr.mime", "a" * 41, "", "../pikachu", "notes"):
            self.assertEqual((art.picture("sprite:" + name), art.has("sprite:" + name)), (None, False), name)   # another name, another case, no name a file may have
        self.assertIsNone(art.picture("sprite:"))
        self.assertTrue(art.has("art/table.png"))                                          # the theme's own pictures as before
        self.assertIs(art.picture("sprite:pikachu"), art.picture("sprite:pikachu"))           # kept, as they are
        bare = art_ui.Art(self.theme)
        self.assertEqual((bare.picture("sprite:pikachu"), bare.has("sprite:pikachu"), bare.fitted("sprite:pikachu", QSize(64, 64))),
                         (None, False, None))                                              # the host said of no directory

    def test_the_picture_of_the_back_of_a_card_is_cut_by_the_round_of_its_corners(self):
        """``Art.rounded`` (2026-12-20, with the UI kit): the picture of the back of a card was cut out of a card and keeps the dark of
        that card's corners (``tools/make_faces.py``) -- drawn as it is, four dark corners would stand on the table.  So it is scaled
        as ``scaled`` scales it and cut by ``BACK_ROUND`` of its width: a corner of the picture is see-through, the rest is the picture's
        own.  Kept, as ``scaled`` is; None where the theme has none."""
        art, back = self.art, self.art.address("card_back")
        cut = art.rounded(back, QSize(52, 74), 1.0)
        self.assertEqual((cut.width(), cut.height(), cut.devicePixelRatioF()), (52, 74, 1.0))
        self.assertIs(cut, art.rounded(back, QSize(52, 74), 1.0))
        self.assertIsNot(cut, art.rounded(back, QSize(52, 74), 2.0))
        self.assertEqual((art.rounded("art/nope.png", QSize(52, 74)), art.rounded(None, QSize(52, 74))), (None, None))
        image, whole = cut.toImage(), art.scaled(back, QSize(52, 74), 1.0).toImage()
        self.assertEqual((image.pixelColor(0, 0).alpha(), whole.pixelColor(0, 0).alpha()), (0, 255))       # the dark corner, gone
        for x, y in ((26, 0), (26, 73), (0, 37), (51, 37), (26, 37)):                                       # ... and nowhere else
            self.assertEqual(image.pixelColor(x, y).name(), whole.pixelColor(x, y).name(), (x, y))

    def test_a_sprite_stands_whole_in_the_window_of_a_card_where_a_portrait_covers_it(self):
        """A sprite stands whole in the window of a card where a portrait covers it, and at its own size (2026-12-20, the user's word
        on the preview: 对方角色卡中 宝可梦的avatar gif，被放的太大了): a sprite
        no larger than it is in its file where the window has the room for it -- until that day every one was drawn as large as the
        window, and the avatars of the Pokémon, most of them 40 to 120 px, were blown up to the card's window and blurred --, scaled
        smooth down to fit where it has not, and a pixel of it a pixel of the page at any device pixel ratio."""
        art = self.art
        fitted = art.fitted("sprite:porygon-z", QSize(64, 64))
        self.assertEqual((fitted.width(), fitted.height(), fitted.devicePixelRatioF(), self.described(fitted)[2]), (2, 1, 1.0, "#00ff00"))
        self.assertIs(fitted, art.fitted("sprite:porygon-z", QSize(64, 64)))                      # kept, as the scaled ones are
        big = art.fitted("sprite:big", QSize(200, 200))
        self.assertEqual((fitted.width(), fitted.height(), big.width(), big.height()), (2, 1, 100, 50))   # their own size
        for address, ratio, wanted in (("sprite:big", 1.0, (64, 32, 1.0)), ("sprite:big", 2.0, (128, 64, 2.0)),
                                       ("sprite:tall", 1.0, (21, 64, 1.0)), ("sprite:pikachu", 2.0, (2, 2, 2.0)),
                                       ("sprite:porygon-z", 1.0, (1, 1, 1.0))):
            got = art.fitted(address, QSize(1, 1) if address == "sprite:porygon-z" else QSize(64, 64), ratio)
            self.assertEqual((got.width(), got.height(), got.devicePixelRatioF()), wanted, (address, ratio))

        self.assertEqual(seat_ui.sprite_address({"id": "pikachu"}), "sprite:pikachu")
        self.assertEqual(seat_ui.sprite_address({"id": "mrmime"}), "sprite:mrmime")
        self.assertEqual(seat_ui.sprite_address({"id": "a_b-c9"}), "sprite:a_b-c9")
        self.assertEqual(seat_ui.SPRITE_ALIASES, {"porygonz": "porygon-z", "landorus": "landorus-therian"})   # the assets keep them under other names
        self.assertEqual(seat_ui.sprite_address({"id": "porygonz"}), "sprite:porygon-z")
        # 土地云 here is the therian form (灵兽形态); the assets keep the incarnate form under the bare name
        self.assertEqual(seat_ui.sprite_address({"id": "landorus"}), "sprite:landorus-therian")
        for hero_id in ("Mr.Mime", ""):                                                     # no name a file may have: no address
            self.assertIsNone(seat_ui.sprite_address({"id": hero_id}))
        window = QRectF(9, 9, 128, 88)
        seats = sample_views.stored()
        standard = next(seat for seat in seats["play"]["seats"] if not seat["me"])
        wild = json.loads((sample_views.VIEWS / "wild.json").read_text(encoding="utf-8"))
        hero = next(seat for seat in wild["seats"] if seat["me"])
        self.assertEqual((hero["hero"]["id"], hero["hero"]["art"]), ("mudsdale", None))
        picture, covers = seat_ui.SeatPlate._portrait(standard, art, window)
        self.assertEqual((covers, (picture.width(), picture.height())), (True, (128, 176)))     # the theme's portrait covers the window
        self.assertEqual(seat_ui.SeatPlate._portrait(hero, art, window), (None, False))       # no portrait, and the host has no sprite
        picture, covers = seat_ui.SeatPlate._portrait(dict(hero, hero=dict(hero["hero"], id="pikachu")), art, window)
        self.assertEqual((covers, self.described(picture)), (False, (1, 1, "#ff0000")))        # the sprite stands whole in it, 1 px


if __name__ == "__main__":
    unittest.main()
