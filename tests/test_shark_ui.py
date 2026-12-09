"""The desktop page, drawn offscreen: what it shows, what a click does, and that a game plays out to its end and is
kept.  Every game comes from a fixed seed, so that every stop is the same each time.  Skipped without PyQt5.

The page is given a dictionary for its settings and a pace without pauses, so that a whole game takes seconds;
what the computer does for the player under 托管 is made just as quick for the test.  One test gives the page
the ``QSettings`` it makes for itself, in a file of the test.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5.QtCore import QEvent, QObject, QRect, QSettings, QSize
    from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QWidget
except ImportError:                                       # pragma: no cover
    raise unittest.SkipTest("PyQt5 is not installed")

from pokeshark import pacing, presenter, records
from pokeshark.table import PLAY, PROMPT, PRESENT, SPECTATE, Table, TableSetup, fingerprint
from pokeshark.ui import card as card_ui
from pokeshark.ui import page as page_module
from pokeshark.ui.action_bar import option_words
from pokeshark.ui.page import MARGIN, MINIMUM_SIZE, SharkPage

from tests import sample_views

ROOT = Path(__file__).resolve().parent.parent
BASE_SEED = 20261207
FIVE = dict(mode="five_player_identity", difficulty="medium", hero="ganning", identity="rebel", seed=BASE_SEED)
DUEL = dict(mode="duel", difficulty="medium", hero="sunquan", identity="", seed=BASE_SEED + 3)
WATCHED = dict(mode="five_player_identity", difficulty="medium", hero="", identity="", seed=BASE_SEED + 2)
PLAYING = "出牌阶段：点一张手牌，再点它要做的事。"
ZHENG = "skill:zhiheng:choose"
FLASH = "flash:card:diamonds_2_standard_2"
APP = None


def setUpModule():
    global APP
    APP = QApplication.instance() or QApplication([])


def turn(until, limit: float = 60.0) -> None:
    """Turn the event loop until ``until()`` holds (the page's timer answers by itself); fail after ``limit`` seconds."""
    start = time.monotonic()
    while not until():
        APP.processEvents()
        if time.monotonic() - start > limit:
            raise AssertionError(f"the page did not get there in {limit} seconds")
    APP.processEvents()


def words(page: SharkPage) -> list[str]:
    return [label.text() for label in (page.top_bar.lbl_mode, page.top_bar.lbl_turn, page.top_bar.lbl_me)]


def buttons(page: SharkPage) -> list[QPushButton]:
    """The buttons shown on the action bar."""
    return [button for button in page.action_bar.findChildren(QPushButton) if button.isVisible()]


def plates(page: SharkPage) -> list[tuple]:
    return [(plate.seat()["id"], plate.seat()["order"], plate.seat()["hero"]["name"], plate.x(), plate.y())
            for plate in page.table_view.plates()]


def last_step(page: SharkPage) -> dict:
    return page.table().record["steps"][-1]


def needed(label) -> int:
    """What Qt says the words of ``label`` take at the width it has, asked of a label that was never painted: Qt's
    measure of a wrapped label goes short only of a label that was painted, inside a panel that a layout centres."""
    measure = QLabel(label.text())
    measure.setWordWrap(True)
    measure.setFont(label.font())
    height = measure.heightForWidth(label.width())
    measure.deleteLater()
    return height


def room(page: SharkPage) -> QRect:
    """The part of the page inside its margin."""
    return page.rect().adjusted(MARGIN, MARGIN, -MARGIN, -MARGIN)


class PageCase(unittest.TestCase):
    """A page on a temporary data directory, with a dictionary for its settings and no pauses."""

    embedded = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.data = Path(self.tmp) / "data"
        self.settings = {}
        self.page = self.new_page()
        self.show(self.page)
        self.ended = []
        self.page.game_ended.connect(self.ended.append)

    def new_page(self, settings=None, **kwargs) -> SharkPage:
        return SharkPage(settings=self.settings if settings is None else settings, data_dir=self.data,
                         embedded=self.embedded, pace=lambda kind: 1, **kwargs)

    @staticmethod
    def show(page: SharkPage, size=(1240, 820)) -> None:
        page.resize(*size)
        page.show()
        APP.processEvents()

    def tearDown(self):
        for page in self.pages():
            page.shutdown()
            page.close()
            page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pages(self) -> list[SharkPage]:
        return [self.page]

    def start(self, **chosen) -> None:
        """Choose in the widgets of the set-up panel and click 开始对局."""
        setup = dict(FIVE, **chosen)
        panel = self.page.setup_panel
        panel.select({key: setup[key] for key in ("mode", "difficulty", "hero", "identity")})
        panel.seed.setText(str(setup["seed"]) if setup["seed"] is not None else "")
        panel.btn_start.click()

    def request(self) -> dict | None:
        model = self.page.model()
        return model["request"] if model else None

    def kind(self) -> str | None:
        asked = self.request()
        return asked["kind"] if asked else None


# ---- the set-up -----------------------------------------------------------------------------------------------


class SetUpTests(PageCase):

    def test_the_page_opens_on_the_set_up_and_is_never_smaller_than_its_least_size(self):
        page = self.page
        self.assertTrue(page.showing_setup())
        self.assertFalse(page.in_game())
        self.assertIsNone(page.model())
        self.assertIsNone(page.table())
        self.assertEqual((MINIMUM_SIZE, page.minimumSize()), ((900, 560), QSize(900, 560)))
        page.resize(900, 560)
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))
        page.resize(700, 500)                           # under its least size the host scrolls
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))
        need = page.minimumSizeHint()                   # the set-up fits in the least size
        self.assertLessEqual(need.width(), page.width())
        self.assertLessEqual(need.height(), page.height())

    def test_the_set_up_offers_the_modes_the_difficulties_the_heroes_and_the_roles(self):
        panel = self.page.setup_panel
        toggles = [(button.text(), button.property("id"), button.isChecked())
                   for button in panel.findChildren(QPushButton) if button.isCheckable()]
        self.assertEqual(toggles, [("斗将：1v1", "duel", True), ("力敌双雄：1v2", "two_heroes", False),
                                   ("尔虞我诈：五人身份局", "five_player_identity", False), ("简单", "simple", True),
                                   ("中等", "medium", False), ("困难", "hard", False)])
        self.assertEqual(panel.chosen(), {"mode": "duel", "difficulty": "simple", "hero": "", "identity": ""})
        self.assertEqual(panel.setup(), {"mode": "duel", "difficulty": "simple", "hero": "", "identity": "", "seed": None})
        self.assertEqual([(panel.roles.itemText(index), panel.roles.itemData(index)) for index in range(panel.roles.count())],
                         [("随机身份", ""), ("主公", "lord"), ("忠臣", "loyalist"), ("反贼", "rebel"), ("内奸", "turncoat")])
        self.assertEqual(panel.heroes.count(), 26)
        self.assertEqual((panel.heroes.itemText(0), panel.heroes.itemData(0)), ("随机武将", ""))
        self.assertEqual((panel.heroes.itemText(1), panel.heroes.itemData(1)), ("魏\u3000曹操（4）", "caocao"))
        self.assertEqual(panel.lbl_hero.text(), "每局从 25 个武将里抽一个。")
        for mode, note, roles in (("斗将：1v1", "和一位电脑武将单挑，先打死对方的一方获胜。", False),
                                  ("力敌双雄：1v2", "你一个人对两位电脑武将，体力多一点；先打死两位获胜。", False),
                                  ("尔虞我诈：五人身份局", "五个人，身份只有主公是明的：主公和忠臣要杀光反贼和内奸，反贼要杀主公，内奸要留到最后。", True)):
            [button for button in panel.findChildren(QPushButton) if button.text() == mode][0].setChecked(True)
            self.assertEqual((panel.lbl_note.text(), panel.roles.isEnabled()), (note, roles))
        panel.heroes.setCurrentIndex(1)
        self.assertTrue(panel.lbl_hero.text().startswith("<div>魏\u3000曹操\u30004 点体力<br/><b>【奸雄】</b>每次受到由牌造成的伤害"))
        self.assertIn("<b>【护驾】</b>主公技，", panel.lbl_hero.text())
        self.assertEqual((panel.btn_start.text(), panel.btn_start.isVisible(), panel.btn_leave.isVisible()),
                         ("开始对局", True, False))

    def test_what_was_chosen_before_is_chosen_again_and_the_seed_is_a_number_or_nothing(self):
        page = self.new_page(settings={"mode": "five_player_identity", "difficulty": "hard", "hero": "guanyu",
                                       "identity": "lord"})
        self.show(page)
        self.assertEqual(page.setup_panel.chosen(), {"mode": "five_player_identity", "difficulty": "hard",
                                                     "hero": "guanyu", "identity": "lord"})
        panel = self.page.setup_panel
        panel.select(DUEL)
        self.assertEqual(panel.chosen(), {"mode": "duel", "difficulty": "medium", "hero": "sunquan", "identity": ""})
        panel.seed.setText("20261210")
        self.assertEqual(panel.setup()["seed"], 20261210)
        panel.seed.setText("12x")
        self.assertIsNone(panel.setup()["seed"])
        panel.seed.setText("")
        self.assertIsNone(panel.setup()["seed"])

    def test_what_the_page_shows_keeps_the_margin_from_the_edge_of_the_page(self):
        page = self.page
        for size in ((1136, 716), (1062, 584), (900, 560)):      # the main area of the lobby at 1440 × 900 and at
            page.resize(*size)
            APP.processEvents()
            self.assertEqual(page.setup_panel.geometry(), room(page), size)     # a stack gives a page its whole
            page.present(dict(sample_views.stored()["opening"]))                # rectangle: the margin is not its own
            APP.processEvents()
            self.assertEqual(page.game.geometry(), room(page), size)
            page._show_setup()
            APP.processEvents()

    def test_words_that_wrap_get_the_height_they_need(self):
        """A label whose words wrap is given the height the words take at the width it has, so that nothing runs
        over what stands under it.  Qt's own way with such a label comes out short here (``ui/label.py``)."""
        page, panel = self.page, self.page.setup_panel

        def under(label):
            """Where what the panel's layout puts under ``label`` begins (the same coordinates as the label);
            None when the label is not laid out by the layout of its parent."""
            layout = label.parentWidget().layout()
            index = layout.indexOf(label)
            return layout.itemAt(index + 1).geometry().top() if 0 <= index < layout.count() - 1 else None

        def settle() -> None:
            """Let Qt lay the page out: it takes a few turns of the loop to share a panel's new height out."""
            for _ in range(12):
                APP.processEvents()

        def fits(label, what) -> None:
            settle()
            self.assertGreaterEqual(label.height(), needed(label), what)
            if under(label) is not None:
                self.assertGreaterEqual(under(label), label.y() + label.height(), what)

        panel.heroes.setCurrentIndex(1)                       # 曹操: two skills, one of them long
        fits(panel.lbl_hero, "the words of a hero")
        for index in range(panel.heroes.count()):             # every hero the set-up offers
            panel.heroes.setCurrentIndex(index)
            fits(panel.lbl_hero, panel.heroes.itemText(index))
        for mode in ("duel", "two_heroes", "five_player_identity"):
            [button for button in panel.findChildren(QPushButton) if button.property("id") == mode][0].setChecked(True)
            fits(panel.lbl_note, f"the note of {mode}")
        page._start(dict(mode="nowhere", difficulty="medium", hero="", identity="", seed=None))
        fits(panel.lbl_warn, "the warning")
        bar = page.action_bar
        for name in ("prompt", "discard", "spectate", "result"):   # the line under the hand
            page.present(dict(sample_views.stored()[name]))
            APP.processEvents()
            fits(bar.lbl_context, f"the context of {name}")
        bar.note("这一步不行：" + "这一步为什么不行要说得很长很长，" * 4)
        settle()
        self.assertGreaterEqual(bar.lbl_note.height(), needed(bar.lbl_note), "a long note under the buttons")
        for widget in (bar.lbl_context, bar.lbl_note):                # inside the line, one under the other
            self.assertTrue(bar.rect().contains(widget.geometry()), widget.objectName())
        self.assertGreaterEqual(bar.flow.geometry().top(), bar.lbl_context.y() + bar.lbl_context.height())
        self.assertGreaterEqual(bar.lbl_note.y(), bar.flow.geometry().bottom())
        hand_bottom = page.hand.mapTo(page, page.hand.rect().bottomLeft()).y()
        bar_top = bar.mapTo(page, bar.rect().topLeft()).y()
        self.assertLess(hand_bottom, bar_top)                    # the line grew upward: the hand is still above it
        self.assertLess(page.hand.mapTo(page, page.hand.rect().bottomLeft()).y(),
                        page.action_bar.mapTo(page, page.action_bar.rect().topLeft()).y())

    def pages(self) -> list[SharkPage]:
        pages = [self.page] + [page for page in APP.topLevelWidgets() if isinstance(page, SharkPage) and page is not self.page]
        return pages


class InTheLobbyTests(PageCase):

    embedded = True

    def test_the_page_leaves_its_title_to_the_host_and_offers_the_way_back(self):
        page, panel = self.page, self.page.setup_panel
        self.assertFalse(page.top_bar.lbl_title.isVisible())
        self.assertTrue(panel.btn_leave.isVisible())
        self.assertEqual(panel.btn_leave.text(), "返回大厅")
        self.assertTrue(panel.isVisible())
        self.assertFalse(page.game.isVisible())
        left = []
        page.leave.connect(lambda: left.append(1))
        panel.btn_leave.click()
        self.assertEqual(left, [1])
        self.assertTrue(page.showing_setup())

    def test_a_game_that_ends_in_the_lobby_is_kept_as_one_played_there(self):
        with mock.patch.object(pacing, "AUTO_MS", 1), mock.patch.object(pacing, "SPECTATE_MS", 1):
            self.start(**DUEL)
            self.page.top_bar.btn_auto.click()
            turn(lambda: self.page.model()["result"] is not None, limit=120)
        line = json.loads(records.record_file(self.data).read_text(encoding="utf-8"))
        self.assertEqual((line["where"], line["setup"]["mode"]), ("lobby", "duel"))


# ---- a game on the page ----------------------------------------------------------------------------------------


class GameTests(PageCase):

    def start_five(self) -> None:
        self.start()

    def test_a_game_is_started_with_what_was_chosen_and_stops_at_its_first_pause(self):
        page = self.page
        self.start_five()
        self.assertTrue(page.in_game())
        self.assertFalse(page.showing_setup())
        self.assertEqual(page.table().setup, TableSetup(mode="five_player_identity", difficulty="medium", hero="ganning",
                                                        identity="rebel", seed=BASE_SEED))
        self.assertEqual(self.settings, {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning",
                                         "identity": "rebel"})
        self.assertEqual((self.kind(), self.request()["id"]), (PRESENT, 1))
        self.assertEqual((page.model()["stage"]["kind"], page.model()["stage"]["text"]), ("play", "孙权使用【杀】"))
        self.assertEqual(words(page), ["尔虞我诈：五人身份局\u3000中等", "第 1 回合\u3000出牌阶段\u3000·\u3000孙权", "你：甘宁（吴）\u3000反贼"])
        bottom = page.table_view.height() - 60           # the four corners: the seats after mine on the left
        self.assertEqual(plates(page), [("AI4", 1, "张飞", 0, bottom), ("AI3", 2, "大乔", 0, 0), ("AI1", 3, "孙权", 704, 0),
                                         ("AI2", 4, "周瑜", 704, bottom)])
        self.assertEqual(bottom, 436)
        self.assertEqual((page.my_plate.seat()["id"], page.my_plate.seat()["hero"]["name"]), ("P1", "甘宁"))
        self.assertEqual(page.log.text().splitlines(), ["[0] 正式对局已建立，使用108张标准牌组。", "[1] 孙权的回合开始。",
                                                        "[1] 孙权使用【杀】。"])
        self.assertEqual(page.action_bar.context(), "孙权\u3000出牌阶段：孙权使用【杀】")
        self.assertEqual(page.action_bar.options(), [])
        self.assertEqual([button.isVisible() for button in (page.action_bar.btn_end, page.action_bar.btn_ok)],
                         [False, False])
        self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (True, True))
        self.assertEqual([card["name"] for card in page.model()["hand"]], ["乐不思蜀", "杀", "闪", "杀"])
        self.assertFalse(any(page.hand.face(card["id"]).clickable() for card in page.model()["hand"]))
        self.assertGreater(page.waiting(), 0)             # the pause is being held

    def test_the_pauses_pass_by_themselves_up_to_the_first_prompt(self):
        page = self.page
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        asked = self.request()
        self.assertEqual((asked["kind"], asked["prompt"], asked["id"]), (PROMPT, "flash", 14))
        self.assertEqual(page.action_bar.context(), "闪响应\u3000甘宁需要为【杀】打出第1张【闪】。")
        self.assertEqual(page.action_bar.options(), ["pass", FLASH])
        self.assertEqual([(card["name"], card["option"], page.hand.face(card["id"]).clickable()) for card in page.model()["hand"]],
                         [("乐不思蜀", None, False), ("杀", None, False), ("闪", FLASH, True), ("杀", None, False)])
        shown = buttons(page)
        self.assertEqual([(button.text(), button.objectName()) for button in shown], [("放弃响应", "Pass"), ("打出", "")])
        self.assertEqual([button.geometry().height() for button in shown], [31, 67])
        self.assertEqual([button.icon().isNull() for button in shown], [True, False])
        self.assertTrue(shown[1].toolTip().startswith("闪\u3000方块 2"))
        self.assertGreaterEqual(shown[1].x(), shown[0].x() + shown[0].width() + 8)
        self.assertEqual([button.isVisible() for button in (page.action_bar.btn_ok, page.action_bar.btn_cancel,
                                                             page.action_bar.btn_end)], [False, False, False])
        self.assertEqual(page.log.count(), 14)
        self.assertEqual(page.top_bar.lbl_turn.text(), "第 1 回合\u3000出牌阶段\u3000·\u3000孙权")

    def test_a_prompt_of_one_answer_is_answered_by_the_card_of_the_hand(self):
        page = self.page
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        APP.processEvents()
        page.hand.face("card:diamonds_2_standard_2").clicked.emit("card:diamonds_2_standard_2")
        self.assertEqual(self.request()["id"], 15)
        self.assertEqual(last_step(page), {"kind": "prompt", "answer": {"type": "choice", "ids": [FLASH]}})
        self.assertEqual(buttons(page), [])                 # the buttons of the prompt are gone at once
        self.assertEqual(page.log.count(), 15)

    def test_a_prompt_of_one_answer_is_answered_by_its_button(self):
        page = self.page
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        APP.processEvents()
        page.action_bar.button("pass").click()
        self.assertEqual(last_step(page), {"kind": "prompt", "answer": {"type": "choice", "ids": ["pass"]}})
        self.assertEqual(self.request()["id"], 15)

    def test_shutting_the_page_down_stops_what_answered_by_itself(self):
        page = self.page
        self.start_five()
        self.assertEqual(self.request()["id"], 1)
        page.shutdown()
        for _ in range(300):
            APP.processEvents()
        self.assertEqual((self.request()["id"], page.waiting()), (1, 0))

    def test_a_start_that_cannot_be_is_said_and_a_slot_that_raises_does_not_take_the_process_down(self):
        page, panel = self.page, self.page.setup_panel
        page._start(dict(mode="nowhere", difficulty="medium", hero="", identity="", seed=None))
        self.assertEqual((panel.lbl_warn.text(), panel.lbl_warn.isVisible(), page.showing_setup()),
                         ("这样开不了一局：unknown mode: nowhere", True, True))
        self.start(**DUEL)
        theme, page._theme = page._theme, None             # what is drawn from is gone: the slot raises
        with self.assertLogs("pokeshark.ui", level="ERROR"):
            page._take(None)
        page._theme = theme
        self.assertEqual((page.action_bar.lbl_note.text(), page.action_bar.lbl_note.isVisible(), self.request()["id"]),
                         ("这一步没有走通；详情在日志里。", True, 1))


class PlayTests(PageCase):

    def setUp(self):
        super().setUp()
        self.start(**DUEL)

    def test_the_play_phase_offers_the_hand_and_what_the_hero_can_do_and_ends_the_turn(self):
        page = self.page
        self.assertEqual((self.kind(), self.request()["id"], page.model()["turn"]), (PLAY, 1, 1))
        self.assertEqual(page.action_bar.context(), PLAYING)
        self.assertEqual(page.action_bar.options(), [ZHENG])
        skill = page.action_bar.button(ZHENG)
        self.assertEqual((skill.text(), skill.objectName()), ("制衡：选择要弃置的牌", "Skill"))
        self.assertEqual(skill.toolTip(), "【制衡】每个出牌阶段限一次，可弃任意张手牌和／或装备，再摸等量牌；至少须弃一张。")
        self.assertEqual([(card["name"], card["suit"], card["rank"], card["usable"], card["n_actions"], card["option"])
                          for card in page.model()["hand"]],
                         [("决斗", "spades", "A", True, 1, None), ("雌雄双股剑", "spades", "2", True, 1, None),
                          ("爪黄飞电", "hearts", "K", True, 1, None), ("决斗", "clubs", "A", True, 1, None),
                          ("杀", "diamonds", "6", True, 1, None)])
        self.assertTrue(all(page.hand.face(card["id"]).clickable() for card in page.model()["hand"]))
        APP.processEvents()
        self.assertTrue(page.action_bar.btn_end.isVisible())
        self.assertEqual(page.top_bar.lbl_me.text(), "你：孙权（吴）")     # a mode without roles: no word for my side
        self.assertIsNone(page.my_plate.seat()["role_name"])
        self.assertEqual([(plate.seat()["id"], plate.seat()["hero"]["name"], plate.seat()["role_name"])
                          for plate in page.table_view.plates()], [("AI1", "黄盖", None)])
        old = self.request()["id"]
        page.action_bar.btn_end.click()
        asked = self.request()                         # five cards in hand and a limit of four: one is to be discarded
        self.assertEqual((asked["kind"], asked["id"], asked["prompt"], asked["min"], asked["max"]), (PROMPT, old + 1, "discard", 1, 1))
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "end"}})
        self.assertEqual(page.action_bar.context(), "弃牌阶段\u3000手牌上限4张；当前5张，还需弃置1张。")
        self.assertEqual(page.action_bar.options(), ["discard:card:hearts_K_standard_1", "discard:card:spades_2_standard_2",
                                                     "discard:card:spades_A_standard_2", "discard:card:clubs_A_standard_2",
                                                     "discard:card:diamonds_6_standard_2"])
        self.assertTrue(all(page.hand.face(card["id"]).clickable() for card in page.model()["hand"]))

    def test_a_card_of_the_hand_is_chosen_and_one_of_its_actions_is_played(self):
        page = self.page
        card = page.model()["hand"][0]
        face = page.hand.face(card["id"])
        self.assertEqual(face.y(), 16)
        face.clicked.emit(card["id"])
        self.assertEqual(page.action_bar.options(), ["play:duel:card:spades_A_standard_2:AI1", ZHENG])
        self.assertTrue(page.action_bar.btn_cancel.isVisible())
        self.assertEqual((face.y(), sorted({page.hand.face(other["id"]).y() for other in page.model()["hand"] if other["id"] != card["id"]})),
                         (0, [16]))
        APP.processEvents()
        action = page.action_bar.button("play:duel:card:spades_A_standard_2:AI1")
        self.assertEqual(action.text(), "使用【决斗】\u3000→ 黄盖")
        action.click()
        self.assertEqual((self.kind(), self.request()["id"]), (PRESENT, 2))
        self.assertEqual(page.table().record["steps"], [{"kind": "play", "answer": {"type": "action", "id": "play:duel:card:spades_A_standard_2:AI1"}}])

    def test_choosing_the_card_again_or_cancel_takes_the_choice_back(self):
        page = self.page
        card = page.model()["hand"][1]
        page.hand.face(card["id"]).clicked.emit(card["id"])
        self.assertEqual(len(page.action_bar.options()), 2)
        self.assertTrue(page.action_bar.btn_cancel.isVisible())
        lines = page.log.count()                       # the model is drawn again; its lines are in the log already
        self.assertGreater(lines, 0)
        page.action_bar.btn_cancel.click()
        self.assertEqual((page.action_bar.options(), page.action_bar.btn_cancel.isVisible(), page.action_bar.context()),
                         ([ZHENG], False, PLAYING))
        self.assertEqual(page.log.count(), lines)
        page.hand.face(card["id"]).clicked.emit(card["id"])
        page.hand.face(card["id"]).clicked.emit(card["id"])
        self.assertEqual(page.action_bar.options(), [ZHENG])

    def test_a_prompt_of_several_answers_keeps_the_choice_until_确定(self):
        page, bar = self.page, self.page.action_bar
        bar.button(ZHENG).click()
        APP.processEvents()
        asked = self.request()
        self.assertEqual((asked["kind"], asked["prompt"], asked["min"], asked["max"], asked["id"]), (PROMPT, "zhiheng_cards", 1, 5, 2))
        self.assertEqual(bar.context(), "制衡\u3000选择一张或多张手牌与／或装备弃置。（可以多选：选好以后点「确定」）")
        self.assertEqual(bar.options(), ["discard:card:hearts_K_standard_1", "discard:card:spades_2_standard_2",
                                         "discard:card:spades_A_standard_2", "discard:card:clubs_A_standard_2",
                                         "discard:card:diamonds_6_standard_2"])
        shown = buttons(page)
        self.assertEqual([(button.text(), button.isCheckable()) for button in shown[:2]], [("确定", False), ("取消", False)])
        self.assertEqual([(button.text(), button.isCheckable(), button.icon().isNull()) for button in shown[2:]],
                         [("", True, False)] * 5)
        self.assertEqual((bar.btn_ok.isVisible(), bar.btn_ok.isEnabled(), bar.btn_cancel.isVisible(), bar.btn_end.isVisible()),
                         (True, False, True, False))
        shown[2].click()
        self.assertEqual((bar.chosen(), bar.btn_ok.isEnabled()), (["discard:card:hearts_K_standard_1"], True))
        shown[4].click()
        self.assertEqual(bar.chosen(), ["discard:card:hearts_K_standard_1", "discard:card:spades_A_standard_2"])
        shown[2].click()
        self.assertEqual(bar.chosen(), ["discard:card:spades_A_standard_2"])
        page.hand.face("card:spades_2_standard_2").clicked.emit("card:spades_2_standard_2")
        self.assertEqual(bar.chosen(), ["discard:card:spades_2_standard_2", "discard:card:spades_A_standard_2"])
        bar.btn_cancel.click()
        self.assertEqual((bar.chosen(), bar.btn_ok.isEnabled(), self.request()["id"]), ([], False, 2))
        bar.btn_ok.click()
        self.assertEqual(self.request()["id"], 2)           # nothing down: nothing is answered
        APP.processEvents()
        shown = buttons(page)                               # the buttons of the line are new since the cancel
        shown[2].click()
        shown[3].click()
        bar.btn_ok.click()
        self.assertEqual((self.kind(), self.request()["id"]), (PLAY, 3))
        self.assertEqual(last_step(page), {"kind": "prompt", "answer": {"type": "choice", "ids": ["discard:card:hearts_K_standard_1",
                                                                                                  "discard:card:spades_2_standard_2"]}})
        self.assertEqual([(card["name"], card["usable"]) for card in page.model()["hand"]],
                         [("决斗", True), ("闪", False), ("决斗", True), ("仁王盾", True), ("杀", True)])


class EndTests(PageCase):

    def test_a_whole_game_plays_out_under_托管_and_is_kept_as_one_record(self):
        page = self.page
        self.start()
        with mock.patch.object(pacing, "AUTO_MS", 1), mock.patch.object(pacing, "SPECTATE_MS", 1):
            page.top_bar.btn_auto.click()
            self.assertEqual((page.top_bar.btn_auto.isChecked(), page.waiting() > 0), (True, True))
            turn(lambda: page.model()["result"] is not None, limit=120)
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "turncoat_side_win", "end_reason": "normal",
                                                  "turns": 65, "outcome_name": "负", "title": "你输了", "text": "内奸赢了"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_text.text(),
                          page.overlay.lbl_facts.text()), (True, "你输了", "内奸赢了", "打了 65 回合\u3000·\u3000种子 20261207"))
        self.assertEqual(words(page), ["尔虞我诈：五人身份局\u3000中等", "对局结束", "你：甘宁（吴）\u3000反贼"])
        self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (False, False))
        self.assertEqual(page.action_bar.context(), "对局结束。")
        path = records.record_file(self.data)
        self.assertEqual(path.relative_to(self.tmp).as_posix(), "data/records.jsonl")
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        line = json.loads(lines[0])
        self.assertEqual(sorted(line), ["data", "engine", "outcome", "rules", "seed", "setup", "steps", "version", "where", "written"])
        self.assertEqual((line["where"], line["seed"], line["setup"]), ("standalone", BASE_SEED, {"mode": "five_player_identity",
                         "difficulty": "medium", "hero": "ganning", "identity": "rebel"}))
        self.assertEqual(line["outcome"], {"outcome": "loss", "result": "turncoat_side_win", "end_reason": "normal", "turns": 65})
        self.assertEqual(len(line["steps"]), 65)
        again = Table.replay(line)
        self.assertEqual((again.result.data(), fingerprint(again) == fingerprint(page.table())),
                         (line["outcome"], True))
        self.assertEqual(self.ended, [line])
        self.assertEqual(records.summary(self.data), {"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0})
        page.overlay.btn_back.click()
        self.assertEqual((page.showing_setup(), page.in_game(), page.overlay.isVisible()), (True, False, False))
        self.assertEqual(page.setup_panel.lbl_stats.text(), "已记录 1 局：胜 0\u3000负 1\u3000平 0\u3000未打完 0")
        self.assertEqual(page.setup_panel.chosen(), {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning",
                                                     "identity": "rebel"})

    def test_resigning_is_asked_for_twice_and_ends_the_game_as_a_loss_that_is_kept(self):
        page = self.page
        self.start(**DUEL)
        page.top_bar.btn_resign.click()
        self.assertEqual((page.top_bar.btn_resign.text(), page.top_bar.armed(), page.model()["result"], self.request()["id"]),
                         ("确认认输", "确认认输", None, 1))
        page.top_bar.btn_resign.click()
        self.assertEqual((page.top_bar.btn_resign.text(), page.top_bar.armed()), ("认输", ""))
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "player_side_loss", "end_reason": "resigned",
                                                  "turns": 1, "outcome_name": "负", "title": "你输了", "text": "你认输了。"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_text.text(),
                          page.overlay.lbl_facts.text()), (True, "你输了", "你认输了。", "打了 1 回合\u3000·\u3000种子 20261210"))
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "resign"}})
        self.assertEqual(records.summary(self.data), {"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0})
        self.assertFalse(page.top_bar.btn_resign.isEnabled())

    def test_再来一局_is_the_same_game_with_another_seed(self):
        page = self.page
        self.start(**DUEL)
        page.top_bar.btn_resign.click()
        page.top_bar.btn_resign.click()
        APP.processEvents()
        page.overlay.btn_again.click()
        self.assertTrue(page.in_game())
        setup = page.table().setup
        self.assertNotEqual(setup.seed, DUEL["seed"])
        self.assertEqual((setup.mode, setup.difficulty, setup.hero, setup.identity), ("duel", "medium", "sunquan", None))
        self.assertEqual((page.overlay.isVisible(), page.model()["result"], page.log.count() > 0), (False, None, True))
        self.assertEqual(self.settings, {"mode": "duel", "difficulty": "medium", "hero": "sunquan"})   # an empty role is not kept

    def test_leaving_is_asked_for_twice_and_drops_the_game_without_a_record(self):
        page = self.page
        self.start(**DUEL)
        page.top_bar.btn_leave.click()
        self.assertEqual((page.top_bar.btn_leave.text(), page.showing_setup(), page.in_game()), ("确认离开", False, True))
        page.top_bar.btn_leave.click()
        self.assertEqual((page.showing_setup(), page.in_game(), page.table(), page.waiting()), (True, False, None, 0))
        self.assertFalse(records.record_file(self.data).exists())

    def test_after_falling_the_page_watches_and_can_skip_to_the_end(self):
        page = self.page
        self.start(**WATCHED)
        self.assertEqual((page.table().setup.seed, page.table().setup.identity), (WATCHED["seed"], None))
        with mock.patch.object(pacing, "AUTO_MS", 1):   # the computer plays for me at once; a spectator's stop is held
            page.top_bar.btn_auto.click()
            turn(lambda: presenter.spectating(page.model()), limit=120)
            self.assertEqual((self.kind(), page.model()["turn"]), (SPECTATE, 31))
            self.assertEqual(page.action_bar.context(), "你已经阵亡，正在观战。")
            self.assertEqual([button.isVisible() for button in (page.action_bar.btn_skip, page.action_bar.btn_end,
                                                                 page.action_bar.btn_ok)], [True, False, False])
            self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (False, False))
            me = next(seat for seat in page.model()["seats"] if seat["me"])
            self.assertEqual((me["alive"], me["hp"], page.model()["hand"]), (False, 0, []))
            self.assertEqual(words(page), ["尔虞我诈：五人身份局\u3000中等", "第 31 回合\u3000准备阶段\u3000·\u3000张辽", "你：甘宁（吴）\u3000反贼"])
            page.action_bar.btn_skip.click()
            turn(lambda: page.model()["result"] is not None, limit=60)
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 51,
                                                  "outcome_name": "负", "title": "你输了", "text": "主公和忠臣赢了"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_facts.text()),
                         (True, "你输了", "打了 51 回合\u3000·\u3000种子 20261209"))
        self.assertEqual(last_step(page), {"kind": "spectate", "answer": {"type": "skip"}})
        self.assertEqual((records.summary(self.data), [record["outcome"] for record in self.ended]),
                         ({"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0},
                          [{"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 51}]))


# ---- the speed ---------------------------------------------------------------------------------------------------


class SpeedTests(PageCase):

    def new_page(self, settings=None, **kwargs):
        return SharkPage(settings=self.settings if settings is None else settings, data_dir=self.data, pace=pacing.Pacer(), **kwargs)

    def pages(self) -> list[SharkPage]:
        return [widget for widget in APP.topLevelWidgets() if isinstance(widget, SharkPage)]

    def test_the_speed_is_chosen_kept_and_read_again(self):
        page = self.page
        self.assertEqual((page.speed(), self.settings), (1, {}))
        toggles = [button for button in page.top_bar.findChildren(QPushButton) if button.objectName() == "Speed"]
        self.assertEqual([(button.text(), button.isChecked()) for button in toggles], [("1×", True), ("2×", False), ("4×", False)])
        toggles[2].click()
        self.assertEqual((page.speed(), page.top_bar.speed(), page._pace("play"), page._pace.speed),
                         (4, 4, pacing.hold_ms("play", 4), 4))
        self.assertEqual(([button.text() for button in toggles if button.isChecked()], self.settings), (["4×"], {"speed": 4}))
        toggles[2].click()
        self.assertEqual(self.settings, {"speed": 4})
        read = []
        for settings in (self.settings, {"speed": "2"}, {"speed": "quick"}, {"speed": None}):
            other = self.new_page(settings=settings)
            self.show(other)
            read.append((other.speed(), other.top_bar.speed(), [button.text() for button in other.top_bar.findChildren(QPushButton)
                                                                if button.objectName() == "Speed" and button.isChecked()]))
        self.assertEqual(read, [(4, 4, ["4×"]), (2, 2, ["2×"]), (1, 1, ["1×"]), (1, 1, ["1×"])])


# ---- what is kept in QSettings ----------------------------------------------------------------------------------


class QSettingsTests(unittest.TestCase):
    """The page keeps what was played in the ``QSettings`` it makes for itself when none is given.  The other
    tests give it a dictionary; ``QSettings`` is asked in its own way (``contains``, ``value``, ``setValue``), and
    until this test was written nothing had shown that the page could use one.  Here they are a file in the
    temporary directory, never the user's own.

    Where the system does not let ``QSettings`` write in that directory (a status other than ``NoError``: a temporary
    directory on a network file system, say) what is on disk is not looked at -- ``QSettings`` then keeps the values
    for the life of the process only, which is its doing and not the page's."""

    CHOSEN = {"mode": "five_player_identity", "difficulty": "hard", "hero": "guanyu", "identity": "lord"}

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.file = os.path.join(self.tmp, "settings.ini")
        self.writes = []
        file, writes = self.file, self.writes

        class Kept(QSettings):
            """The page's own settings -- it asks for ``QSettings("PokeShark", "settings")`` -- in the file of this test."""

            def __init__(self, *_args, **_kwargs):
                super().__init__(file, QSettings.IniFormat)

            def setValue(self, key, value):
                writes.append(key)
                super().setValue(key, value)

        patcher = mock.patch.object(page_module, "QSettings", Kept)
        patcher.start()
        self.addCleanup(patcher.stop)

    def new_page(self) -> SharkPage:
        page = SharkPage(data_dir=Path(self.tmp) / "data", pace=pacing.Pacer())
        page.resize(1240, 820)
        page.show()
        APP.processEvents()
        return page

    @staticmethod
    def close(page: SharkPage) -> None:
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_the_speed_and_what_was_chosen_are_kept_and_read_again(self):
        page = self.new_page()
        self.assertIsInstance(page._settings, QSettings)
        self.assertEqual((page.speed(), page.setup_panel.chosen(), page._settings.allKeys()),
                         (1, {"mode": "duel", "difficulty": "simple", "hero": "", "identity": ""}, []))
        toggles = [button for button in page.top_bar.findChildren(QPushButton) if button.objectName() == "Speed"]
        toggles[1].click()
        self.assertEqual((page.speed(), page.top_bar.speed()), (2, 2))
        panel = page.setup_panel
        panel.select(self.CHOSEN)
        panel.seed.setText("20261209")
        panel.btn_start.click()
        APP.processEvents()
        self.assertTrue(page.in_game())
        self.assertEqual(self.writes, ["speed", "mode", "difficulty", "hero", "identity"])   # a setting is written when it changes
        kept = QSettings(self.file, QSettings.IniFormat)             # another reader of the same settings
        self.assertEqual([str(kept.value(key)) for key in kept.allKeys()],
                         ["hard", "guanyu", "lord", "five_player_identity", "2"])
        self.close(page)
        again = self.new_page()
        self.addCleanup(self.close, again)
        self.assertEqual((again.speed(), again.top_bar.speed(), again.setup_panel.chosen(), again.setup_panel.seed.text()),
                         (2, 2, self.CHOSEN, ""))                     # the seed is not kept
        again.setup_panel.btn_start.click()                           # the same choices once more: nothing is written again
        APP.processEvents()
        self.assertTrue(again.in_game())
        self.assertEqual(self.writes, ["speed", "mode", "difficulty", "hero", "identity"])
        control = QSettings(os.path.join(self.tmp, "control.ini"), QSettings.IniFormat)
        control.setValue("probe", 1)
        control.sync()
        if control.status() == QSettings.NoError:                     # this machine lets QSettings write here
            self.assertEqual(Path(self.file).read_text(),
                             "[General]\ndifficulty=hard\nhero=guanyu\nidentity=lord\nmode=five_player_identity\nspeed=2\n")




# ---- no window but the page's own --------------------------------------------------------------------------------


class NoWindowOfItsOwnTests(unittest.TestCase):
    """Nothing of the page is ever a window of its own.  A widget shown before it has its parent is one for a
    moment: a button outside the window that takes the focus from the window the page is on, so that in the lobby
    the row that is on draws without its focus ring afterwards.  No picture of the page shows it; the events do."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.shown = []
        self.pages = []
        shown, pages = self.shown, self.pages

        class Spy(QObject):
            """Every widget shown as a window, the pages of this test excepted: a ``Show`` event to a top-level widget."""

            def eventFilter(self, watched, event):
                if isinstance(watched, QWidget) and event.type() == QEvent.Show and watched.isWindow() and watched not in pages:
                    shown.append(f"{type(watched).__name__}:{watched.objectName() or ''}")
                return False
        self.spy = Spy()
        APP.installEventFilter(self.spy)
        self.addCleanup(APP.removeEventFilter, self.spy)

    def close(self, page: SharkPage) -> None:
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_nothing_is_shown_as_a_window_while_a_page_is_built_and_played_on(self):
        for embedded in (True, False):
            self.shown.clear()
            page = SharkPage(settings={}, data_dir=Path(self.tmp) / "data", embedded=embedded, pace=lambda kind: 1)
            self.pages.append(page)
            try:
                page.resize(1240, 820)
                page.show()
                page.present(dict(sample_views.stored()["discard"]))
                APP.processEvents()
                panel = page.setup_panel
                panel.select(DUEL)
                panel.seed.setText("20261210")
                panel.btn_start.click()
                turn(lambda: presenter.waits_for_person(page.model()))
                self.assertEqual((page.in_game(), self.shown), (True, []), embedded)     # built, shown, drawn from a
                others = [widget for widget in APP.topLevelWidgets() if widget not in self.pages and widget.isVisible()]   # sample, a game begun
                self.assertEqual(others, [], embedded)                                     # and no window of the page's is left either
            finally:
                self.close(page)
                self.pages.remove(page)


# ---- the samples on the page ------------------------------------------------------------------------------------


class SampleTests(PageCase):

    @classmethod
    def setUpClass(cls):
        cls.made = sample_views.build()
        theme = presenter.Theme.load()

        def first_play(mode):
            table = Table(TableSetup(mode=mode, difficulty="medium", hero="sunquan", seed=BASE_SEED + 3), presentation=True)
            transition = table.start()
            after = 0
            while transition.request.kind != PLAY:
                model = presenter.game_view(table, theme, after=after)
                after = model["seq"]
                transition = table.step(transition.request.id, table.computer_answer(transition.request))
            return presenter.game_view(table, theme, after=after)

        cls.duel, cls.two = first_play("duel"), first_play("two_heroes")

    def shown(self, model, size) -> list[QPushButton]:
        self.page.resize(*size)
        APP.processEvents()
        self.page.present(dict(model))
        APP.processEvents()
        return buttons(self.page)

    def test_every_sample_fits_the_page_at_the_sizes_the_lobby_gives(self):
        page = self.page
        for name in ("opening", "play", "prompt", "discard", "spectate", "result"):
            model = self.made[name]
            for size in ((1136, 716), (1062, 584), (900, 560)):  # the main area of the lobby under the head of its
                shown = self.shown(model, size)                   # page at 1440 × 900, at 1366 × 768, and the least size
                view, bar = page.table_view, page.action_bar
                stage, piles = view._stage.geometry(), view._piles.geometry()
                need = page.minimumSizeHint()
                self.assertEqual(page.size(), QSize(*size), (name, size))
                self.assertLessEqual(need.width(), size[0], (name, size))
                self.assertLessEqual(need.height(), size[1], (name, size))
                self.assertTrue(all(view.rect().contains(plate.geometry()) for plate in view.plates()), (name, size))
                self.assertTrue(view.rect().contains(stage) and stage.width() > 0 and stage.height() > 0, (name, size, stage))
                self.assertTrue(stage.contains(piles), (name, size))
                faces = [face for face in page.hand._faces.values() if not face.isHidden()]
                self.assertTrue(all(page.hand.rect().contains(face.geometry()) for face in faces), (name, size))
                self.assertTrue(all(bar.rect().contains(button.geometry()) for button in shown), (name, size))
        page.resize(720, 456)                               # the least main area of the lobby (1024 × 640): the page
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))    # stays at its least size and the host scrolls

    def test_what_each_sample_shows(self):
        page, bar = self.page, self.page.action_bar
        made = self.made
        self.shown(made["opening"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), ("周瑜\u3000出牌阶段：周瑜使用【杀】", []))
        self.assertEqual([button.isVisible() for button in (bar.btn_ok, bar.btn_cancel, bar.btn_end, bar.btn_skip)], [False] * 4)
        self.assertEqual(words(page), ["尔虞我诈：五人身份局\u3000中等", "第 1 回合\u3000出牌阶段\u3000·\u3000周瑜", "你：甘宁（吴）\u3000反贼"])
        stage = page.table_view._stage
        self.assertEqual((stage._text, stage._targets, [face.card()["name"] for face in stage._faces if face.isVisible()]),
                         ("周瑜使用【杀】", "→ 孙权", ["杀"]))
        bottom = page.table_view.height() - 60
        self.assertEqual([(plate.seat()["id"], plate.x(), plate.y(), plate.width(), plate.height()) for plate in page.table_view.plates()],
                         [("AI4", 0, bottom, 280, 60), ("AI3", 0, 0, 280, 60), ("AI1", 600, 0, 280, 60), ("AI2", 600, bottom, 280, 60)])
        self.assertEqual((page.table_view.geometry(), bottom), (QRect(0, 50, 880, 448), 388))
        self.shown(made["play"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), (PLAYING, []))
        self.assertEqual([button.isVisible() for button in (bar.btn_ok, bar.btn_cancel, bar.btn_end, bar.btn_skip)],
                         [False, False, True, False])
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), card["usable"], card["option"] is not None)
                          for card in made["play"]["hand"]],
                         [("闪电", True, True, False), ("乐不思蜀", True, True, False), ("桃园结义", True, True, False),
                          ("闪电", True, True, False), ("杀", True, True, False)])
        self.assertEqual(words(page), ["尔虞我诈：五人身份局\u3000中等", "第 37 回合\u3000出牌阶段\u3000·\u3000张飞", "你：张飞（蜀）\u3000主公"])
        self.assertEqual((page.my_plate.seat()["hero"]["name"], len(page.my_plate._chips), page.my_plate._rows), ("张飞", 3, 1))
        self.shown(made["prompt"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), ("闪响应\u3000甘宁需要为【杀】打出第1张【闪】。", ["pass", FLASH, "flash:card:hearts_K_standard_2"]))
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), card["usable"], card["option"] is not None)
                          for card in made["prompt"]["hand"]], [("闪", True, False, True)] * 2)
        self.shown(made["discard"], (1136, 772))
        self.assertEqual(bar.context(), "弃牌阶段\u3000手牌上限5张；当前6张，还需弃置1张。")
        self.assertEqual(bar.options(), ["discard:card:hearts_Q_EX_1", "discard:card:spades_A_standard_1", "discard:card:hearts_A_standard_1",
                                         "discard:card:diamonds_3_standard_1", "discard:card:clubs_K_standard_2", "discard:card:diamonds_10_standard_1"])
        self.shown(made["spectate"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), ("你已经阵亡，正在观战。", []))
        self.assertEqual([button.isVisible() for button in (bar.btn_ok, bar.btn_cancel, bar.btn_end, bar.btn_skip)], [False, False, False, True])
        self.assertEqual((page.top_bar.btn_auto.isEnabled(), page.top_bar.btn_resign.isEnabled(), page.model()["hand"]), (False, False, []))
        self.shown(made["result"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), ("对局结束。", []))
        self.assertEqual(words(page)[1:], ["对局结束", "你：甘宁（吴）\u3000反贼"])
        self.assertEqual([button.isVisible() for button in (bar.btn_ok, bar.btn_cancel, bar.btn_end, bar.btn_skip)], [False] * 4)

    def test_the_duel_and_the_one_against_two_put_their_seats_where_they_are(self):
        page = self.page
        self.shown(self.duel, (1136, 772))
        self.assertEqual([(plate.seat()["id"], plate.x(), plate.y(), plate.width()) for plate in page.table_view.plates()],
                         [("AI1", 300, 0, 280)])          # the only other seat: at the top, in the middle
        self.assertEqual((page.action_bar.context(), page.action_bar.options()), (PLAYING, [ZHENG]))
        self.assertEqual([card["name"] for card in page.model()["hand"]], ["决斗", "雌雄双股剑", "爪黄飞电", "决斗", "杀"])
        self.shown(self.two, (1136, 772))
        middle = (page.table_view.height() - 60) // 2    # two: one on each side, in the middle of the table's height
        self.assertEqual([(plate.seat()["id"], plate.seat()["order"], plate.x(), plate.y()) for plate in page.table_view.plates()],
                         [("AI1", 1, 0, middle), ("AI2", 2, 600, middle)])
        self.assertEqual((page.table_view.height(), middle), (448, 194))
        self.assertEqual(len(page.model()["hand"]), 7)
        self.assertEqual([card["name"] for card in page.model()["hand"]],
                         ["决斗", "雌雄双股剑", "闪", "无中生有", "爪黄飞电", "决斗", "闪"])


# ---- a card as a picture ----------------------------------------------------------------------------------------


class CardTests(unittest.TestCase):

    def test_a_card_is_drawn_at_every_size_and_as_a_picture_for_a_button(self):
        theme = presenter.Theme.load()
        card = presenter.card_view("card:hearts_Q_standard_1", theme)
        self.assertEqual(card_ui.SIZES, {"hand": (78, 110), "mini": (52, 74), "mid": (84, 118), "stage": (104, 146), "wide": (128, 180)})
        for name, (width, height) in card_ui.SIZES.items():
            face = card_ui.CardFace(name)
            self.assertEqual((face.width(), face.height(), face.sizeHint()), (width, height, QSize(width, height)))
            face.set_card(dict(card, name="青龙偃月刀", tag="武器"))
            face.show()
            APP.processEvents()
            image = face.grab().toImage()
            self.assertEqual((image.width(), image.height()), (width, height), name)
            face.close()
        pixmap = card_ui.card_pixmap(card)
        self.assertEqual((pixmap.width(), pixmap.height(), pixmap.devicePixelRatio()), (78, 110, 2.0))
        self.assertEqual(card_ui.tooltip_of(card), "桃\u3000红桃 Q\n受伤时可对自己使用并回复1点体力；有人濒死时也可用来救援。")
        self.assertEqual(card_ui.tooltip_of(None), "")
        for suit in ("spades", "hearts", "clubs", "diamonds"):
            box = card_ui.suit_path(suit).boundingRect()
            self.assertGreaterEqual((box.left(), box.top()), (0.0, 0.0), suit)
            self.assertLessEqual((box.right(), box.bottom()), (12.1, 12.1), suit)
            self.assertGreater(box.width(), 9.0, suit)

    def test_what_is_written_beside_the_picture_of_a_card(self):
        self.assertEqual([option_words(label) for label in (
            "打出【闪】（diamonds:8）", "使用【无懈可击】（diamonds:Q）", "弃置手牌（杀 clubs:10）", "绝影 spades:5", "提供手牌【杀】（clubs:10）",
            "弃置坐骑【紫骍】", "再使用【杀】（杀 clubs:3）", "替换为手牌（diamonds:2）", "令大乔摸一张牌", "杀 clubs:10")],
            ["打出", "使用", "弃置手牌", "", "提供手牌", "弃置坐骑", "再使用", "替换为手牌", "令大乔摸一张牌", ""])


# ---- the window --------------------------------------------------------------------------------------------------


class WindowTests(unittest.TestCase):

    def test_run_py_puts_the_same_control_in_a_window_of_its_own(self):
        spec = importlib.util.spec_from_file_location("shark_run", ROOT / "run.py")
        run = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run)
        tmp = tempfile.mkdtemp(prefix="shark_ui_")
        try:
            window = run.build_window(data_dir=Path(tmp) / "data", settings={})
            page = window.centralWidget()
            self.assertIsInstance(page, SharkPage)
            self.assertEqual((window.minimumSize(), window.windowTitle(), run.DEFAULT_SIZE),
                             (QSize(900, 560), "PokeShark 0.1.0", (1240, 820)))
            window.show()
            APP.processEvents()
            self.assertEqual((page.showing_setup(), page.top_bar.lbl_title.isVisible(), (window.width(), window.height())),
                             (True, False, (1240, 820)))          # the title stands on the page of the game
            page.setup_panel.btn_start.click()
            APP.processEvents()
            self.assertEqual((page.in_game(), page.top_bar.lbl_title.isVisible()), (True, True))
            window.close()
            page.shutdown()
            window.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
