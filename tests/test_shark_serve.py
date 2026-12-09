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

from pokeshark.server import VERSION

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("shark_serve", ROOT / "serve.py")
serve = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(serve)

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
                self.assertEqual((status, head["content-type"], body), (200, kind, (serve.WEB / name).read_bytes()))
                self.assertEqual({header: head[header] for header in ("x-content-type-options", "x-frame-options", "cache-control")},
                                 {"x-content-type-options": "nosniff", "x-frame-options": "DENY", "cache-control": "no-cache"})
        for path in ("/nope", "/../pokeshark/table.py", "/shark.js%20", "/WS"):
            with self.subTest(path=path):
                self.assertEqual(get(self.port, "GET", path)[0], 404)
        self.assertEqual(get(self.port, "HEAD", "/")[::2], (200, b""))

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
            self.assertEqual(get(int(found.group(2)), "GET", "/")[::2], (200, (serve.WEB / "index.html").read_bytes()))
            process.send_signal(signal.SIGINT)
            _out, said = process.communicate(timeout=10)
            self.assertEqual((process.returncode, said), (0, ""))
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            shutil.rmtree(room, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
