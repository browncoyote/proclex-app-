"""Text transport: proclex packets inside Meshtastic text messages.

Meshtastic app 2.8.x removed its cross-process (AIDL) API, so third-party apps cannot hand it raw
bytes. What it does accept is shared plain text, which it sends as an ordinary text message.
Wire text:  "PX1:" + base64url(envelope, no padding)   (21-byte command -> 32 chars)
"""
import base64

from proclex_core import ProclexError

PREFIX = "PX1:"
MAX_TEXT_CHARS = 220  # one Meshtastic text message holds roughly 230 bytes; leave headroom
_ALPHABET = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


def _b64u(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def to_text(packet: bytes) -> str:
    text = PREFIX + _b64u(packet)
    if len(text) > MAX_TEXT_CHARS:
        raise ProclexError(f"malform: packet needs {len(text)} characters; one text message carries {MAX_TEXT_CHARS}")
    return text


def from_text(text: str) -> bytes:
    t = text.strip()
    if not t.startswith(PREFIX):
        raise ProclexError("malform: not a proclex text message")
    body = t[len(PREFIX):]
    if not body or len(body) > MAX_TEXT_CHARS or not set(body) <= _ALPHABET or len(body) % 4 == 1:
        raise ProclexError("malform: invalid proclex text body")
    raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
    if _b64u(raw) != body:  # reject non-canonical encodings (nonzero trailing bits)
        raise ProclexError("malform: non-canonical proclex text body")
    return raw
