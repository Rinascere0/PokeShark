"""The look of the page: its colours, its font and its stylesheet.

Dark, to sit beside the lobby of Pokemon Battle Env.  The stylesheet is set on the page control itself and never
on the application, so that the look of whatever hosts the page does not change.

The art of the theme (``ui/art.py``) changes two things in it: the keys are drawn with the frames of the theme and
take no background of their own, and the names the page writes large go in the font of the theme.
"""

from __future__ import annotations

import re

TOKENS = {
    "background": "#141c24",      # the page
    "table": "#203632",          # the felt of the table
    "surface": "#253240",         # panels
    "card": "#2c3b4c",            # buttons, chips
    "border": "#3a4c61",
    "accent": "#c6a460",          # action: the chosen card, the seat whose turn it is
    "accent_dim": "#8a7448",
    "target": "#60b3d0",          # a seat that what is chosen can be for
    "text": "#e9edf4",
    "muted": "#9aa7b9",
    "disabled": "#626d7b",
    "danger": "#d16b65",
    "success": "#65b994",          # vigour
    "hover": "#33445a",
    "pressed": "#22303f",
    "selected": "#4a3f25",
    "primary": "#c6a460",
    "primary_hover": "#d4b473",
    "primary_pressed": "#b09050",
    "on_primary": "#1c1408",       # what is written on the key that confirms
    "paper": "#f5eedc",           # a card's face
    "ink": "#22262e",             # what is printed on it
    "red_suit": "#c0392b",
    "black_suit": "#23272e",
    "face_ink": "#241812",       # what the page writes over the picture that is the whole front of a card (ui.card)
    "face_red": "#d81e2c",       # the sign of a red suit there
    "face_rim": "#f7ecd2",       # a rim under every letter and sign written over such a picture
    "red_suit_lit": "#ff9a92",   # the same on a dark panel (a seat's card, the log): black would not show
    "private": "#c6a460",         # a line of the log only I was told
    "turn": "#7f8da3",            # the number of a turn in the log
    "skill": "#b07fd6",           # a line of the log that tells of a skill
    "judgement": "#9a6bbf",      # one that tells of a judgement
    "tooltip": "#0d121b",
}

FONT = ('"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", '
        '"Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif')
NAMES = ('__DISPLAY__, "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", '
         '"Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif')
"""The family of the theme's font first, then the page's own: a letter the theme's font has not is drawn in the
page's own (the words of the keys are written in it)."""

STYLE = """
QWidget { color: @text@; font-family: __FONT__; font-size: 13px; }
QLabel { background: transparent; }
QLabel#Title { font-size: 16px; font-weight: 600; }
QLabel#Subtitle { color: @muted@; font-size: 13px; }
QLabel#Headline { font-size: 34px; font-weight: 700; }
QLabel#Verdict { font-size: 16px; color: @muted@; }
QLabel#Context { color: @text@; font-size: 13px; }
QLabel#Turn { color: @accent@; font-size: 14px; font-weight: 700; }
QLabel#HintLine { color: @text@; font-size: 14px; font-weight: 600; }
QLabel#Detail { color: @muted@; font-size: 12px; }
/* the six phases of a turn on the line above the table: the one the game is in golden, those before it dim */
QLabel#Phase { color: @muted@; background: @card@; border: 1px solid @border@; border-radius: 9px; padding: 0 7px;
              font-size: 11px; }
QLabel#PhaseOn { color: @on_primary@; background: @accent@; border: 1px solid @accent@; border-radius: 9px;
                padding: 0 7px; font-size: 11px; font-weight: 700; }
QLabel#PhaseDone { color: @disabled@; background: transparent; border: 1px solid @border@; border-radius: 9px;
                  padding: 0 7px; font-size: 11px; }
QPushButton#Level { padding: 2px 8px; min-height: 14px; font-size: 11px; }
QPushButton#Shut { padding: 2px 0; min-width: 20px; }
QLabel#Hint { color: @muted@; font-size: 12px; }
QLabel#Note { color: @danger@; font-size: 13px; }
QFrame#Panel { background: @surface@; border: 1px solid @border@; border-radius: 10px; }
QFrame#Console { background: @surface@; border: 1px solid @border@; border-radius: 12px; }
QFrame#TopBar, QFrame#LogPanel { background: @surface@; border: 1px solid @border@; border-radius: 10px; }
QFrame#Overlay { background-color: rgba(18, 24, 31, 214); }
QPushButton { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px;
              padding: 5px 14px; min-height: 19px; }
QPushButton:hover { background: @hover@; border-color: #5a7091; }
QPushButton:pressed { background: @pressed@; }
QPushButton:disabled { color: @disabled@; border-color: #2e3b4a; background: #1f2a36; }
QPushButton:checked { background: @selected@; border-color: @accent@; color: #ffffff; }
QPushButton:focus { border-color: @accent@; }
QPushButton#Primary { background: @primary@; border-color: @primary@; color: @on_primary@; font-weight: 700;
                      padding: 7px 26px; }
QPushButton#Primary:hover { background: @primary_hover@; }
QPushButton#Primary:pressed { background: @primary_pressed@; }
QPushButton#Primary:disabled { background: #2e3a48; border-color: #2e3a48; color: @disabled@; }
QPushButton#Danger { color: @danger@; border-color: #6e3a3d; }
QPushButton#Danger:hover { background: #3a2628; border-color: @danger@; }
QPushButton#Danger:checked, QPushButton#Danger[arming="true"] { background: @danger@; color: #ffffff;
                                                                border-color: @danger@; }
QPushButton#Speed, QPushButton#Log { padding: 4px 9px; min-width: 30px; }
QPushButton#Pass { color: @muted@; }
QPushButton#Skill { color: @accent@; border-color: @accent_dim@; padding: 4px 6px; }
QFrame#AnswerKeys QPushButton { padding: 7px 6px; }
/* the keys that answer are one under the other (ui/action_bar.py, AnswerKeys): each as tall as the key that confirms,
   and its words in the middle of the key's width (直接看结局, five, fit in the 96 of the box) */
QPushButton#Skill:hover { background: @hover@; border-color: @accent@; }
QPushButton#Skill:disabled { color: @disabled@; border-color: @border@; background: transparent; }
QPushButton#Skill:checked { background: @selected@; border-color: @accent@; color: #ffffff; }
QLabel#SkillTag { color: @muted@; background: @card@; border: 1px solid @border@; border-radius: 6px; font-size: 12px; }
QPushButton#Option { padding: 4px 10px; text-align: left; }
QPushButton#Pack { padding: 5px 8px; font-size: 12px; }     /* the keys of the packs: six in one line of the set-up */
/* the codex (ui/codex.py): the lines of the entry shown; the keys of the groups of a tab are the keys of the packs, and an
   entry is a small key -- the colour of a hero's kingdom along the left of it is the page's to set */
QPushButton#CodexEntry { padding: 5px 9px; font-size: 12px; }
QTextBrowser#Codex { background: transparent; border: none; padding: 2px 6px 2px 0; font-size: 13px; }
QComboBox { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px; padding: 4px 10px;
            min-height: 22px; }
QComboBox:hover { border-color: #55688a; }
QComboBox:disabled { color: @disabled@; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: @surface@; color: @text@; border: 1px solid @border@;
                              selection-background-color: @selected@; selection-color: #ffffff; outline: 0; }
QLineEdit { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px; padding: 4px 10px;
            min-height: 20px; }
QLineEdit:disabled { color: @disabled@; }
QTextBrowser#Log { background: transparent; border: none; padding: 2px 4px 4px 6px; font-size: 12px; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #42556c; border-radius: 4px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #566c88; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background: @tooltip@; color: @text@; border: 1px solid #465571; padding: 5px 7px; font-size: 12px; }
"""

FRAMED = """
QPushButton[key] { background: transparent; border-color: transparent; }
QPushButton[key]:hover { background: transparent; border-color: transparent; }
QPushButton[key]:pressed { background: transparent; border-color: transparent; }
QPushButton[key]:focus { border-color: transparent; }
QPushButton[key]:disabled { background: transparent; border-color: transparent; color: @disabled@; }
QPushButton#Primary[key], QPushButton#Primary[key]:hover, QPushButton#Primary[key]:pressed { background: transparent;
                      border-color: transparent; color: #ffffff; }
QPushButton#Primary[key]:disabled { background: transparent; border-color: transparent; color: @disabled@; }
"""
"""The keys when the theme has frames for them: the frame is painted by the key (``ui/action_bar.Key``), and the
stylesheet leaves the background to it.  Everything else about the keys -- their padding, their sizes, the colours of
their words -- is as without a frame."""

NAMED = """
QPushButton[key] { font-family: __NAMES__; }
"""
"""The words of the keys in the font of the theme, when it has one."""


def paint(text: str) -> str:
    """``@name@`` in ``text`` becomes the colour ``name`` of the tokens."""
    return re.sub(r"@([a-z_]+)@", lambda found: TOKENS[found.group(1)], text)


def stylesheet(family: str | None = None, framed: bool = False) -> str:
    """The stylesheet of the page control.  ``framed``: the theme has frames for its keys (``FRAMED``).  ``family``:
    the family Qt gives the font of the theme, when it has one: the keys are written in it (``NAMED``)."""
    style = STYLE + (FRAMED if framed else "")
    if family is not None:
        style += NAMED.replace("__NAMES__", NAMES.replace("__DISPLAY__", '"' + family.replace('"', "") + '"'))
    return paint(style).replace("__FONT__", FONT)
