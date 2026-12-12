"""The web page of PokeShark, served from this repository by the standard library alone.

    python serve.py [--host 127.0.0.1] [--port 8765]

``http://127.0.0.1:8765/`` is then the whole page.  The game runs in this process (``pokeshark.server.SharkLink``
plays it; the browser is the screen of the one seat a person plays), and the games that ended are kept in
``saves/`` beside those of ``run.py``.  In the lobby of Pokemon Battle Env that repository's server gives the
same page and hands the same link its own WebSocket; what is here is only the small server of the repository on
its own.

The page's files are three and named here (``PAGES``): nothing else is given out, but the pictures of the theme
under ``/art/`` (``ART``), and only those the theme has -- and, where ``--sprites`` names a directory of the host's,
the sprites it keeps for the heroes the theme has no portrait of under ``/sprites/`` (``SPRITES``): files of that
directory and of no other, by names the page makes of a hero's id.  A browser may play from the page it was served from (its
origin has to be the host it asked for), and up to ``MAX_LINKS`` pages play at once.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import struct
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:                  # so that ``pokeshark`` is found from wherever this is started
    sys.path.insert(0, str(ROOT))

from pokeshark.server import Gone, SharkLink, art_file  # noqa: E402

WEB = ROOT / "pokeshark" / "web"
"""Where the page's files are."""
PAGES = {"": ("index.html", "text/html; charset=utf-8"),
         "/": ("index.html", "text/html; charset=utf-8"),
         "/index.html": ("index.html", "text/html; charset=utf-8"),
         "/shark.js": ("shark.js", "text/javascript; charset=utf-8"),
         "/shark.css": ("shark.css", "text/css; charset=utf-8")}
"""The pages, by the path they are asked for: the file under ``WEB`` and its type."""
ART = "/art/"
"""Where the pictures of the theme are given from: this and an address of its art (``presenter.find_art``, as the
model carries it: ``art/card/tao.png``).  Only what the theme has is given (``pokeshark.server.art_file``)."""
ART_ADDRESS = re.compile(r"art/[A-Za-z0-9_.\-/]+\Z")
"""The shape of such an address; whether there is a picture there is the theme's to say."""
SPRITES = "/sprites/"
"""Where the sprites the host keeps are given from when ``--sprites`` named their directory (2026-12-11: the heroes of
the wild kingdom are named after Pokemon, and their sprites stay in the assets of the host, out of this repository)."""
SPRITE_NAME = re.compile(r"[a-z0-9_-]{1,40}\.(gif|png|jpg|webp)\Z")
"""A file of the sprites by its name: what ``ui/art.py`` asks for (``sprite:<name>``), nothing a page could make a path of."""
SPRITE_TYPES = {".gif": "image/gif", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp"}
"""The shape of such an address; whether there is a picture there is the theme's to say."""
SOCKET_PATH = "/ws"
"""Where the page plays."""
DEFAULT_HOST, DEFAULT_PORT = "127.0.0.1", 8765
MAX_LINKS = 16
"""How many pages may play at once."""
MAX_FRAME = 1 << 20
"""The longest frame a page may send."""
IDLE_SECONDS = 120
"""How long a page may say nothing before it is asked whether it is still there."""
IDLE_PINGS = 3
"""How many times it may be asked without an answer."""
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
CONTINUATION, TEXT, BINARY, CLOSE, PING, PONG = 0x0, 0x1, 0x2, 0x8, 0x9, 0xA
TOO_LONG, NOT_A_FRAME, NOT_UTF8 = 1009, 1002, 1007
HOST_NAME = re.compile(r"[A-Za-z0-9.\-:\[\]]+")


# -- frames -------------------------------------------------------------------------------------------------------

def accept_key(key: str) -> str:
    """What answers a ``Sec-WebSocket-Key``."""
    return base64.b64encode(hashlib.sha1((key + GUID).encode("ascii")).digest()).decode("ascii")


def _xor(payload: bytes, mask: bytes) -> bytes:
    return bytes(byte ^ mask[index & 3] for index, byte in enumerate(payload))


def read_exact(stream, count: int) -> bytes:
    data = b""
    while len(data) < count:
        piece = stream.read(count - len(data))
        if not piece:
            raise EOFError
        data += piece
    return data


def read_frame(stream) -> tuple[int, bool, bytes]:
    """The next frame of ``stream``: ``(opcode, last, payload)``, unmasked.

    ``EOFError`` when nothing more comes; ``ValueError`` for what is not a frame of this protocol (bits set that
    no extension here speaks of); ``OverflowError`` for a frame longer than ``MAX_FRAME``.
    """
    head = read_exact(stream, 2)
    if head[0] & 0x70:
        raise ValueError("bits set that no extension here speaks of")
    length = head[1] & 0x7F
    if length == 126:
        length = struct.unpack("!H", read_exact(stream, 2))[0]
    elif length == 127:
        length = struct.unpack("!Q", read_exact(stream, 8))[0]
    if length > MAX_FRAME:
        raise OverflowError(length)
    mask = read_exact(stream, 4) if head[1] & 0x80 else b""
    payload = read_exact(stream, length)
    return head[0] & 0x0F, bool(head[0] & 0x80), _xor(payload, mask) if mask else payload


def write_frame(stream, opcode: int, payload: bytes, *, last: bool = True, mask: bytes = b"") -> None:
    """Write one frame; a page masks what it sends (``mask``), a server does not."""
    length = len(payload)
    head = bytes([(0x80 if last else 0) | opcode])
    flag = 0x80 if mask else 0
    if length < 126:
        head += bytes([flag | length])
    elif length < 1 << 16:
        head += bytes([flag | 126]) + struct.pack("!H", length)
    else:
        head += bytes([flag | 127]) + struct.pack("!Q", length)
    stream.write(head + (mask + _xor(payload, mask) if mask else payload))
    stream.flush()


# -- the playing page --------------------------------------------------------------------------------------------

class Socket:
    """One end of the WebSocket of a page (RFC 6455): its text messages come out of ``texts()``; ``send_json``
    puts a message on it; a ping is answered, a close is echoed.  Nothing here knows a game."""

    def __init__(self, stream, out) -> None:
        self._stream, self._out = stream, out
        self._lock = threading.Lock()

    def put(self, opcode: int, payload: bytes) -> None:
        with self._lock:
            try:
                write_frame(self._out, opcode, payload)
            except OSError as error:                # noqa: BLE001 - how it failed is the socket's story
                raise Gone(type(error).__name__) from None

    def send_json(self, message) -> None:
        self.put(TEXT, json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))

    def end(self, code: int, reason: str) -> None:
        self.put(CLOSE, struct.pack("!H", code) + reason.encode("utf-8"))

    def texts(self):
        """The text messages the page sends, whole, until it closes or goes away.  A binary message is skipped.
        ``Gone`` when the page cannot be written to."""
        parts: list[bytes] = []
        kind: int | None = None
        idle = 0
        while True:
            try:
                opcode, last, payload = read_frame(self._stream)
            except TimeoutError:
                idle += 1
                if idle >= IDLE_PINGS:
                    return
                self.put(PING, b"")
                continue
            except EOFError:
                return
            except OverflowError:
                self.end(TOO_LONG, "a frame over a megabyte")
                return
            except (ValueError, OSError):
                self.end(NOT_A_FRAME, "not a frame of this protocol")
                return
            idle = 0
            if opcode == CLOSE:
                self.put(CLOSE, payload)
                return
            if opcode == PING:
                self.put(PONG, payload)
                continue
            if opcode in (TEXT, BINARY):
                if kind is not None:
                    self.end(NOT_A_FRAME, "a message inside a message")
                    return
                kind = opcode
            elif opcode != CONTINUATION or kind is None:
                self.end(NOT_A_FRAME, "not a frame a page of this game sends")
                return
            parts.append(payload)
            if sum(len(part) for part in parts) > MAX_FRAME:
                self.end(TOO_LONG, "a message over a megabyte")
                return
            if last:
                if kind == TEXT:
                    try:
                        yield b"".join(parts).decode("utf-8")
                    except UnicodeDecodeError:
                        self.end(NOT_UTF8, "not UTF-8")
                        return
                parts, kind = [], None          # a binary message is skipped


def converse(page: Socket, *, data_dir=None, where: str = "standalone") -> None:
    """Play with one page: tell it what the set-up offers, then take its messages until it goes away."""
    link = SharkLink(page.send_json, data_dir=data_dir, where=where)
    try:
        link.hello()
        for text in page.texts():
            try:
                message = json.loads(text)
            except ValueError:
                link.refuse("a message is JSON")
                continue
            link.handle(message)
    except Gone:
        pass
    finally:
        link.close()


# -- the server ---------------------------------------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "PokeShark"
    sys_version = ""
    timeout = IDLE_SECONDS

    def log_message(self, *_args) -> None:          # a game on someone's own machine says nothing per request
        pass

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == SOCKET_PATH:
            self.play()
            return
        if path.startswith(ART):
            self.art(path[len(ART):])
            return
        if path.startswith(SPRITES):
            self.sprite(path[len(SPRITES):])
            return
        page = PAGES.get(path)
        if page is None:
            self.send_error(HTTPStatus.NOT_FOUND, "There is no such page here.")
            return
        name, kind = page
        body = (WEB / name).read_bytes()
        if name == "index.html":
            # where the page asks for the sprites of the host: said by the page only where this server gives them
            body = body.replace(b"__SPRITES__", SPRITES.encode() if self.server.sprites else b"")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        if kind.startswith("text/html"):
            self.send_header("Content-Security-Policy", self.policy())
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    do_HEAD = do_GET

    def art(self, address: str) -> None:
        """A picture of the theme (``/art/<address>``): one the theme has, or nothing."""
        found = art_file(address) if ART_ADDRESS.fullmatch(address) else None
        if found is None:
            self.send_error(HTTPStatus.NOT_FOUND, "There is no such picture here.")
            return
        body = found[0].read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", found[1])
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def sprite(self, name: str) -> None:
        """A sprite of the host (``/sprites/<name>``): a file of the directory ``--sprites`` named, and no other."""
        found = self.server.sprites / name if self.server.sprites and SPRITE_NAME.fullmatch(name) else None
        if found is None or not found.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "There is no such picture here.")
            return
        body = found.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", SPRITE_TYPES[found.suffix])
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def policy(self) -> str:
        """What the page may load: itself, nothing else; it may talk to this host only."""
        host = self.headers.get("Host") or ""
        if not HOST_NAME.fullmatch(host):
            host = DEFAULT_HOST
        return ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                f"connect-src 'self' ws://{host} wss://{host}; base-uri 'none'; form-action 'none'; "
                "frame-ancestors 'none'")

    def play(self) -> None:
        """The page opens the WebSocket and plays on it until it goes away."""
        key = self.headers.get("Sec-WebSocket-Key")
        origin = urlsplit(self.headers.get("Origin") or "").netloc.lower()
        host = (self.headers.get("Host") or "").lower()
        if self.headers.get("Upgrade", "").strip().lower() != "websocket" or not key \
                or self.headers.get("Sec-WebSocket-Version") != "13":
            self.send_error(HTTPStatus.BAD_REQUEST, "This address is a WebSocket, not a page.")
            return
        if origin and origin != host:
            self.send_error(HTTPStatus.FORBIDDEN, "This page is served elsewhere.")
            return
        if not self.server.admit():
            self.send_error(HTTPStatus.SERVICE_UNAVAILABLE, "Too many pages are playing; try again soon.")
            return
        self.send_response(HTTPStatus.SWITCHING_PROTOCOLS, "Switching Protocols")
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept_key(key))
        self.end_headers()
        self.close_connection = True
        try:
            converse(Socket(self.rfile, self.wfile), data_dir=self.server.data_dir)
        finally:
            self.server.release()


class Server(ThreadingHTTPServer):
    """The pages and the games: it counts the pages playing, so that not more than ``max_links`` do at once."""

    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, *, data_dir=None, max_links: int = MAX_LINKS, sprites=None) -> None:
        super().__init__(address, Handler)
        self.data_dir = data_dir
        self.sprites = Path(sprites) if sprites else None      # where the host keeps sprites for heroes the theme has no portrait of
        self.max_links = max_links
        self.links = 0
        self._counting = threading.Lock()

    def admit(self) -> bool:
        with self._counting:
            if self.links >= self.max_links:
                return False
            self.links += 1
            return True

    def release(self) -> None:
        with self._counting:
            self.links -= 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Serve the web page of PokeShark and play in the browser.")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"to answer on (default {DEFAULT_HOST})")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"to answer on (default {DEFAULT_PORT}; 0 chooses)")
    parser.add_argument("--sprites", default=None,
                        help="a directory of the host's with sprites for the heroes the theme has no portrait of "
                             "(Pokemon Battle Env: resource/assets/pkm), given to the page under /sprites/")
    args = parser.parse_args(argv)
    server = Server((args.host, args.port), sprites=args.sprites)
    host, port = server.server_address[:2]
    print(f"PokeShark's page: http://{host}:{port}/   (Ctrl+C stops it)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
