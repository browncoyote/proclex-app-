"""proclex -> Meshtastic Remote Hardware (GPIO) bridge.

The destination radios run stock Meshtastic firmware, which cannot execute proclex. What it can do is
the Remote Hardware module: WRITE_GPIOS sets pins on a remote node. proclex's boolean flag tokens map
onto pins, and the phone/CLI talks to its own radio over the firmware's client protocol (ToRadio).
No proclex envelope or HMAC rides on this path: the firmware's only protection is the 'gpio' channel key.
"""
import struct

from proclex_core import ProclexError

REMOTE_HARDWARE_APP = 2  # meshtastic.PortNum
WRITE_GPIOS = 1          # meshtastic.HardwareMessage.Type
FLAGS = {"sig": "sig_active", "rx": "rx_active", "tx": "tx_active", "all": "scope_all", "self": "scope_self", "kish": "halted"}


def _varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | 0x80 if n else b)
        if not n:
            return bytes(out)


def _v(field: int, value: int) -> bytes:  # varint field; proto3 omits zero
    return _varint(field << 3) + _varint(value) if value else b""


def _f32(field: int, value: int) -> bytes:
    return _varint(field << 3 | 5) + struct.pack("<I", value)


def _b(field: int, data: bytes) -> bytes:
    return _varint(field << 3 | 2) + _varint(len(data)) + data


def to_radio_write(node_num: int, channel: int, mask: int, value: int, packet_id: int, hop_limit: int = 3, want_ack: bool = True) -> bytes:
    """ToRadio{ packet: MeshPacket{ to, channel, decoded: Data{ portnum=2, payload=HardwareMessage } } }"""
    if not (0 < node_num <= 0xFFFFFFFF and 0 < packet_id <= 0xFFFFFFFF and 0 <= channel <= 7):
        raise ProclexError("malform: node number, packet id or channel out of range")
    if not (0 < mask < 1 << 64 and 0 <= value < 1 << 64 and value & ~mask == 0):
        raise ProclexError("malform: GPIO mask/value out of range (value may only set bits inside mask)")
    hw = _v(1, WRITE_GPIOS) + _v(2, mask) + _v(3, value)
    data = _v(1, REMOTE_HARDWARE_APP) + _b(2, hw)
    pkt = _f32(2, node_num) + _v(3, channel) + _b(4, data) + _f32(6, packet_id) + _v(9, hop_limit) + _v(10, int(want_ack))
    return _b(1, pkt)


def want_config(config_id: int) -> bytes:
    """ToRadio{ want_config_id } -- the handshake that starts a client session with the radio."""
    return _v(3, config_id)


def gpio_write_for(state, pins: dict, touched) -> tuple:
    """Pins to write after a directive ran: (mask, value, unmapped_tokens). Only flags the directive assigned."""
    mask = value = 0
    unmapped = []
    for tok in dict.fromkeys(touched):  # unique, in order
        if tok not in FLAGS:
            continue
        pin = pins.get(tok)
        if pin is None:
            unmapped.append(tok)
            continue
        if isinstance(pin, bool) or not isinstance(pin, int) or not 0 <= pin <= 63:
            raise ProclexError(f"malform: pin for {tok!r} must be an integer 0-63")
        mask |= 1 << pin
        if getattr(state, FLAGS[tok]):
            value |= 1 << pin
    return mask, value, unmapped
