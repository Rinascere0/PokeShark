"""The small server of the repository (``serve.py``): the page's three files and one WebSocket, over a real socket.

``Page`` is a page as the server sees one -- the handshake by hand, then frames read and written with the server's
own codec (a page masks what it sends; the server does not).
"""

from __future__ import annotations

import contextlib
import http.client
import importlib.util
import json
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from pokeshark import presenter, server as game_server
from pokeshark.data import cards as card_data
from pokeshark.data import heroes as hero_data
from pokeshark.server import VERSION

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("shark_serve", ROOT / "serve.py")
serve = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(serve)
server = game_server

FIVE = {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning", "identity": "rebel", "seed": 20261207}
NO_GAMES = {"games": 0, "win": 0, "loss": 0, "draw": 0, "unfinished": 0}
KEY = "dGhlIHNhbXBsZSBub25jZQ=="
MASK = b"\x01\x02\x03\x04"
POLICY = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
          "connect-src 'self' ws://{host} wss://{host}; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class Page:
    """A page as the server sees one: the handshake, then frames."""

    def __init__(self, port: int, *, origin: str | None = None, key: str = KEY, upgrade: bool = True) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.inp = self.sock.makefile("rb")
        self.outp = self.sock.makefile("wb")
        lines = [f"GET {serve.SOCKET_PATH} HTTP/1.1", f"Host: 127.0.0.1:{port}", "Connection: Upgrade"]
        if upgrade:
            lines.append("Upgrade: websocket")
        lines += [f"Sec-WebSocket-Key: {key}", "Sec-WebSocket-Version: 13"]
        if origin:
            lines.append(f"Origin: {origin}")
        self.outp.write(("\r\n".join(lines) + "\r\n\r\n").encode("ascii"))
        self.outp.flush()
        first = self.inp.readline().decode("latin-1").strip()
        self.status = int(first.split()[1])
        self.head: dict[str, str] = {}
        while True:
            line = self.inp.readline().decode("latin-1").strip()
            if not line:
                break
            name, _, value = line.partition(":")
            self.head[name.strip().lower()] = value.strip()

    def send(self, payload, *, opcode: int = serve.TEXT, last: bool = True) -> None:
        with contextlib.suppress(OSError):               # a server that closed first is the case under test
            serve.write_frame(self.outp, opcode, payload.encode("utf-8") if isinstance(payload, str) else payload,
                              last=last, mask=MASK)

    def frame(self) -> tuple:
        return serve.read_frame(self.inp)

    def message(self) -> dict:
        opcode, _last, payload = self.frame()
        if opcode != serve.TEXT:                         # a close where a message was looked for
            raise AssertionError(f"the server sent {opcode}, not a message")
        return json.loads(payload.decode("utf-8"))


def get(port: int, method: str, path: str, headers: dict | None = None) -> tuple[int, dict, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(method, path, headers=headers or {})
        answer = connection.getresponse()
        return answer.status, {name.lower(): value for name, value in answer.getheaders()}, answer.read()
    finally:
        connection.close()


def until(condition, limit: float = 5.0) -> bool:
    end = time.monotonic() + limit
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return condition()


class ServeTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.room = Path(tempfile.mkdtemp(prefix="shark_serve_"))
        cls.server = serve.Server(("127.0.0.1", 0), data_dir=cls.room / "data")
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.port = cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.room, ignore_errors=True)

    def page(self, **options) -> Page:
        page = Page(self.port, **options)
        self.addCleanup(page.sock.close)
        return page

    def test_the_page_and_its_two_files_are_given_and_nothing_else(self):
        for path, name, kind in (("/", "index.html", "text/html; charset=utf-8"),
                                 ("/shark.js", "shark.js", "text/javascript; charset=utf-8"),
                                 ("/shark.css", "shark.css", "text/css; charset=utf-8")):
            with self.subTest(path=path):
                status, head, body = get(self.port, "GET", path)
                # the page as it is given: its placeholder for the address of the sprites is filled in (nothing: this
                # server was told of no directory of them)
                self.assertEqual((status, head["content-type"], body), (200, kind, (serve.WEB / name).read_bytes().replace(b"__SPRITES__", b"")))
                self.assertEqual({header: head[header] for header in ("x-content-type-options", "x-frame-options", "cache-control")},
                                 {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "cache-control": "no-cache"})
        for path in ("/nope", "/../pokeshark/table.py", "/shark.js%20", "/WS"):
            with self.subTest(path=path):
                self.assertEqual(get(self.port, "GET", path)[0], 404)
        self.assertEqual(get(self.port, "HEAD", "/")[::2], (200, b""))

    def test_the_pictures_of_the_theme_are_given_and_nothing_else(self):
        """``/art/``: the pictures of the theme, by the addresses the model gives them in and in their types -- and
        nothing else: not a picture the theme does not have, not a way out of its directory, not another sort of file."""
        theme = presenter.Theme.load()
        self.assertEqual(len(theme.art["card"]), 61)          # a face for every card of the rules: the 军争 eleven (2026-12-23),
                                                              # the sixteen environments (2026-12-25) and the two tricks of
                                                              # the pack (2026-12-27) included
        self.assertEqual(sorted(theme.art["card"])[:4], ["arrows", "axe", "bagua_formation", "baiyin_lion"])
        self.assertEqual(sorted(set(theme.art["card"]) & {"defog", "rapid_spin"}), ["defog", "rapid_spin"])
        pack = {card.kind_id for card in card_data.C01_DEFINITIONS}
        self.assertEqual((len(pack), sorted(pack)[:3]), (23, ["aqua_ring", "defog", "electric_terrain"]))
        # every kind has its picture save the five of 2027-01-03, for which the user has given no face yet (paper cards)
        undrawn = {"aqua_ring", "light_screen", "reflect", "substitute", "tailwind"}
        self.assertEqual(sorted(kind.kind_id for kind in card_data.CARD_KINDS if kind.kind_id in theme.art["card"]),
                         sorted(kind.kind_id for kind in card_data.CARD_KINDS if kind.kind_id not in undrawn))
        self.assertEqual([game_server.art_file(f"art/card/{kind}.png") for kind in sorted(undrawn)], [None] * 5)
        self.assertEqual(len(theme.art["hero"]), len(hero_data.STANDARD_HEROES))     # the wild kingdom has no portraits yet
        # the table is the UI kit's picture since 2026-12-20 (``art/table.png``), and the frames of the keys are gone with the kit
        for address in ("art/table.png", "art/card/tao.png", "art/hero/guanyu.png", "art/card_back.png", "art/display.ttf"):
            with self.subTest(address=address):
                self.assertEqual(theme.art_path(address), ROOT / "pokeshark" / "themes" / "sanguosha" / address)
                path, kind = server.art_file(address)
                status, head, body = get(self.port, "GET", serve.ART + address)
                self.assertEqual((status, head["content-type"], body), (200, kind, path.read_bytes()))
                self.assertEqual((head["cache-control"], head["x-content-type-options"]), ("no-cache", "nosniff"))
                self.assertNotIn("x-frame-options", head)              # a picture is not a page
        self.assertEqual(get(self.port, "HEAD", serve.ART + "art/table.png")[::2], (200, b""))
        # the kit of the battle's show (2026-12-29) is theme art like the rest: its atlases and its textures are pictures, its
        # sounds are given in as ``audio/wav`` -- the host of the lobby gives a page nothing of this repository but what
        # ``art_file`` names --, and what it says of itself (the manifest) travels in the set-up's form, not as a file
        kit = presenter.setup_form(theme)["fx"]
        self.assertEqual((len(kit["manifest"]), len(kit["textures"]), len(kit["sfx"])), (29, 8, 12))
        for address, kind in ((kit["manifest"]["slash"]["file"], "image/png"), (kit["textures"]["rain"], "image/png"),
                              (kit["sfx"]["impact"], "audio/wav")):
            with self.subTest(address=address):
                self.assertTrue(address.startswith("art/fx/"), address)
                path, given = server.art_file(address)
                status, head, body = get(self.port, "GET", serve.ART + address)
                self.assertEqual((status, head["content-type"], body), (200, given, path.read_bytes()))
                self.assertEqual(given, kind)
                self.assertEqual(head["cache-control"], "no-cache")
        self.assertEqual(get(self.port, "HEAD", serve.ART + kit["sfx"]["impact"])[::2], (200, b""))
        # the second pack of the show (2026-12-29) is served the same way, by the addresses its own catalog gives; what it
        # says of itself -- the catalog, and the atlas table beside it -- travels in the form
        second = kit["r2"]
        self.assertEqual((len(second["atlases"]), len(second["textures"]), len(second["sfx"])), (15, 7, 7))
        for address, kind in ((second["atlases"]["flame"]["file"], "image/png"), (second["textures"]["sun_rays"]["file"], "image/png"),
                              (second["sfx"]["amb_rain"]["file"], "audio/wav")):
            with self.subTest(address=address):
                self.assertTrue(address.startswith("art/fx/r2/"), address)
                path, given = server.art_file(address)
                status, head, body = get(self.port, "GET", serve.ART + address)
                self.assertEqual((status, head["content-type"], body), (200, kind, path.read_bytes()))
                self.assertEqual(given, kind)
        for address in ("art/nope.png", "art/../serve.py", "art/card/../../serve.py", "art/%2e%2e/serve.py", "art/presenter.py",
                        "art", "art/", "ART/table.png", "art//table.png", "art/card/tao.png;x", "art/table.jpg",
                        "art/faces.json",                   # what it says of the faces the model carries: not a file a page asks for
                        "art/fx/manifest.json", "art/fx", "art/fx/atlases", "art/fx/atlases/nope.png", "art/fx/sfx/../manifest.json",
                        "art/fx/r2/catalog.json", "art/fx/r2/manifest.json", "art/fx/r2", "art/fx/r2/atlases/nope.png",
                        "art/fx/r2/sfx/../catalog.json"):
            with self.subTest(address=address):
                self.assertEqual(get(self.port, "GET", serve.ART + address)[0], 404)
        self.assertEqual((server.art_file("art/table.png", presenter.Theme({"id": "x", "name": "x"})),
                          server.art_file(None), server.art_file(["art/table.png"])), (None, None, None))

    def test_the_page_may_load_itself_and_talk_to_its_own_host_only(self):
        status, head, body = get(self.port, "GET", "/")
        host = f"127.0.0.1:{self.port}"
        self.assertEqual((status, head["content-security-policy"]), (200, POLICY.format(host=host)))
        self.assertNotIn("content-security-policy", get(self.port, "GET", "/shark.js")[1])
        self.assertEqual(get(self.port, "GET", "/", {"Host": "a host; with odd words"})[1]["content-security-policy"],
                         POLICY.format(host=serve.DEFAULT_HOST))
        for needle in (b'href="shark.css"', b'src="shark.js"', f'data-ws="{serve.SOCKET_PATH}"'.encode()):
            self.assertIn(needle, body)

    def test_a_page_plays_over_the_websocket(self):
        page = self.page()
        self.assertEqual((page.status, page.head["upgrade"], page.head["connection"]),
                         (101, "websocket", "Upgrade"))
        self.assertEqual(page.head["sec-websocket-accept"], serve.accept_key(KEY))
        form = page.message()
        self.assertEqual((form["kind"], form["v"], form["stats"]), ("form", VERSION, NO_GAMES))
        page.send(json.dumps({"v": 1, "kind": "open", **FIVE}))
        table = page.message()
        self.assertEqual((table["kind"], table["view"]["request"]["id"], table["view"]["request"]["kind"]), ("table", 1, "present"))
        page.send("not json")
        self.assertEqual(page.message(), {"v": VERSION, "kind": "refused", "request": None, "reason": "message", "detail": "a message is JSON"})
        page.send(json.dumps({"v": 1, "kind": "answer", "request": 99, "answer": {"type": "presented"}}))
        self.assertEqual(page.message(), {"v": VERSION, "kind": "refused", "request": 99, "reason": "stale_request",
                                          "detail": "waiting for 1, not 99"})
        answer = json.dumps({"v": 1, "kind": "answer", "request": 1, "answer": {"type": "presented"}})
        page.send(answer[:10], last=False)
        page.send(answer[10:], opcode=serve.CONTINUATION)
        table = page.message()
        self.assertEqual((table["kind"], table["view"]["request"]["id"], table["view"]["request"]["kind"]), ("table", 2, "present"))
        page.send(json.dumps({"v": 1, "kind": "leave"}))
        self.assertEqual(page.message()["kind"], "form")

    def test_what_keeps_a_connection_alive_or_ends_it(self):
        page = self.page()
        self.assertEqual(page.message()["kind"], "form")
        page.send(b"hello", opcode=serve.PING)
        self.assertEqual(page.frame(), (serve.PONG, True, b"hello"))
        page.send(b"\x00\x01\x02", opcode=serve.BINARY)
        page.send(json.dumps({"v": 1, "kind": "leave"}))
        self.assertEqual(page.message()["kind"], "form")       # the binary message was skipped
        page.send(b"x" * (serve.MAX_FRAME + 1))
        opcode, _last, payload = page.frame()
        self.assertEqual((opcode, struct.unpack("!H", payload[:2])[0]), (serve.CLOSE, 1009))
        self.assertTrue(until(lambda: self.server.links == 0))

    def test_only_a_page_served_from_here_may_play(self):
        self.assertEqual(self.page(origin="http://elsewhere.example").status, 403)
        self.assertEqual(self.page(upgrade=False).status, 400)
        self.assertEqual(self.page(key="").status, 400)
        page = self.page(origin=f"http://127.0.0.1:{self.port}")
        self.assertEqual((page.status, page.message()["kind"]), (101, "form"))
        self.assertTrue(until(lambda: self.server.links == 1))

    def test_how_many_pages_play_at_once(self):
        room = Path(tempfile.mkdtemp(prefix="shark_serve_"))
        self.addCleanup(shutil.rmtree, room, True)
        server = serve.Server(("127.0.0.1", 0), data_dir=room / "data", max_links=1)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        port = server.server_address[1]
        first, second = Page(port), Page(port)
        self.addCleanup(second.sock.close)
        self.addCleanup(first.sock.close)
        self.assertEqual((first.status, second.status, server.links), (101, 503, 1))
        self.assertEqual(first.message()["kind"], "form")
        first.send(json.dumps({"v": 1, "kind": "leave"}))
        self.assertEqual(first.message()["kind"], "form")
        first.send(b"\x03\xe8", opcode=serve.CLOSE)
        self.assertEqual(first.frame(), (serve.CLOSE, True, b"\x03\xe8"))
        self.assertTrue(until(lambda: server.links == 0))
        third = Page(port)
        self.addCleanup(third.sock.close)
        self.assertEqual(third.status, 101)

    def test_the_entry_point_serves_the_page_and_stops_at_ctrl_c(self):
        room = Path(tempfile.mkdtemp(prefix="shark_serve_"))
        process = subprocess.Popen([sys.executable, str(ROOT / "serve.py"), "--port", "0"], cwd=room, text=True,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            first = process.stdout.readline().strip()
            found = re.search(r"http://([\d.]+):(\d+)/", first)
            self.assertIsNotNone(found, first)
            self.assertEqual(first, f"PokeShark's page: http://{serve.DEFAULT_HOST}:{found.group(2)}/   (Ctrl+C stops it)")
            self.assertEqual(get(int(found.group(2)), "GET", "/")[::2], (200, (serve.WEB / "index.html").read_bytes().replace(b"__SPRITES__", b"")))
            process.send_signal(signal.SIGINT)
            _out, said = process.communicate(timeout=10)
            self.assertEqual((process.returncode, said), (0, ""))
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            shutil.rmtree(room, ignore_errors=True)


# ---- the sprites of the host -------------------------------------------------------------------------------------
GIF = (b"GIF89a\x01\x00\x01\x00\x81\x00\x00\xff\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00!\xff\x0bNETSCAPE2.0"
       b"\x03\x01\x00\x00\x00!\xf9\x04\x00\x0a\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x08\x04\x00\x01"
       b"\x04\x04\x00!\xf9\x04\x01\x0a\x00\x01\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x81\x00\x00\xff\x00\x00\x00"
       b"\x00\x00\x00\x00\x00\x00\x08\x04\x00\x01\x04\x04\x00;")
"""An animated picture of one pixel: its first frame is red."""
PNG = (b"\x89PNG\x0d\x0a\x1a\x0a\x00\x00\x00\x0dIHDR\x00\x00\x00\x02\x00\x00\x00\x01\x08\x06\x00\x00\x00\xf4\x22"
       b"\x7f\x8a\x00\x00\x00\x11IDATx\x9ccd\xf8\xcf\xf0\x9f\x81\x81\x81\x01\x00\x0c\x06\x02\x00\x84\xfb\x0b\x80"
       b"\x00\x00\x00\x00IEND\xaeB`\x82")
"""A picture two pixels wide and one high, green."""


class SpriteTests(unittest.TestCase):
    """``/sprites/`` (2026-12-11): where ``--sprites`` named a directory of the host's, the sprites it keeps for the heroes the
    theme has no portrait of are given by the name a page asks for them by -- a file of that directory and no other --, and
    the page's script is told where they are; where no directory was named nothing is given and the page is told of none."""

    @classmethod
    def setUpClass(cls):
        cls.room = Path(tempfile.mkdtemp(prefix="shark_serve_sprites_"))
        cls.sprites = cls.room / "pkm"
        cls.sprites.mkdir()
        for name, picture in (("pikachu.gif", GIF), ("porygon-z.png", PNG), ("Pikachu.png", PNG), ("notes.txt", b"not a picture")):
            (cls.sprites / name).write_bytes(picture)
        cls.server = serve.Server(("127.0.0.1", 0), data_dir=cls.room / "data", sprites=cls.sprites)
        cls.plain = serve.Server(("127.0.0.1", 0), data_dir=cls.room / "data-plain")
        for server in (cls.server, cls.plain):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.port, cls.bare = cls.server.server_address[1], cls.plain.server_address[1]

    @classmethod
    def tearDownClass(cls):
        for server in (cls.server, cls.plain):
            server.shutdown()
            server.server_close()
        shutil.rmtree(cls.room, ignore_errors=True)

    def test_the_sprites_of_the_host_are_given_by_their_names_and_nothing_else(self):
        self.assertEqual((serve.SPRITES, serve.SPRITE_NAME.pattern), ("/sprites/", r"[a-z0-9_-]{1,40}\.(gif|png|jpg|webp)\Z"))
        for name, kind, picture in (("pikachu.gif", "image/gif", GIF), ("porygon-z.png", "image/png", PNG)):
            with self.subTest(name=name):
                status, head, body = get(self.port, "GET", serve.SPRITES + name)
                self.assertEqual((status, head["content-type"], body), (200, kind, picture))
                self.assertEqual((head["cache-control"], head["x-content-type-options"]), ("public, max-age=86400", "nosniff"))
                self.assertNotIn("x-frame-options", head)                    # a picture is not a page
        self.assertEqual(get(self.port, "HEAD", serve.SPRITES + "pikachu.gif")[::2], (200, b""))
        for name in ("Pikachu.png", "pikachu.GIF", "nope.gif", "pikachu", "../serve.py", "%2e%2e/serve.py", "a.b.gif", "pikachu.gif;x",
                     "a" * 41 + ".gif", "pikachu.gif/", "notes.txt", ""):
            with self.subTest(name=name):                                    # not a name a file may have, not a picture, not there
                self.assertEqual(get(self.port, "GET", serve.SPRITES + name)[0], 404)

    def test_the_page_is_told_where_the_sprites_are_only_where_they_are_given(self):
        with_sprites, without = get(self.port, "GET", "/")[2], get(self.bare, "GET", "/")[2]
        self.assertIn(b'<script src="shark.js" data-ws="/ws" data-art="/art/" data-sprites="/sprites/"></script>', with_sprites)
        self.assertIn(b'<script src="shark.js" data-ws="/ws" data-art="/art/" data-sprites=""></script>', without)
        self.assertNotIn(b"__SPRITES__", with_sprites + without)
        self.assertEqual(get(self.bare, "GET", serve.SPRITES + "pikachu.gif")[0], 404)


if __name__ == "__main__":
    unittest.main()
