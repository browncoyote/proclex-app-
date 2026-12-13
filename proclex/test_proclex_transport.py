import random
import unittest

from proclex_core import ProclexError
from proclex_envelope_v2 import ReplayTracker, pack_envelope_v2, unpack_envelope_v2
from proclex_transport import MAX_TEXT_CHARS, PREFIX, from_text, to_text


class TestTextTransport(unittest.TestCase):
    def test_round_trip_random_lengths(self) -> None:
        rng = random.Random(4)
        for n in range(1, 160):
            raw = bytes(rng.randrange(256) for _ in range(n))
            try:
                text = to_text(raw)
            except ProclexError:
                self.assertGreater(len(PREFIX) + (n * 4 + 2) // 3, MAX_TEXT_CHARS)
                continue
            self.assertTrue(text.startswith(PREFIX))
            self.assertEqual(from_text(text), raw)
            self.assertEqual(from_text("  " + text + "\n"), raw)

    def test_rejects_malformed_text(self) -> None:
        good = to_text(b"\x20\x00\x01\x20\x01\x10\x01\x00\x00\x00\x01\x02")
        for bad in ("", "hello", "PX1:", "px1:" + good[4:], "PX1:abc$", "PX1:a", PREFIX + "A" * 221, good + "=", "PX2:" + good[4:]):
            with self.subTest(text=bad[:20]), self.assertRaises(ProclexError):
                from_text(bad)
        # non-canonical: "AR" decodes to the same byte as "AQ" but carries stray trailing bits
        self.assertEqual(from_text("PX1:AQ"), b"\x01")
        with self.assertRaises(ProclexError):
            from_text("PX1:AR")

    def test_too_large_for_one_message(self) -> None:
        with self.assertRaises(ProclexError):
            to_text(bytes(180))

    def test_full_path_envelope_through_text(self) -> None:
        key = b"correct-horse-battery"
        pkt = pack_envelope_v2(["f", "green", "mora", "D2"], key_id=1, src_node_id=0x2001, dst_node_id=0x1001, ctr=7,
                               secret=key, allowed_src_by_key_id={1: [0x2001]})
        text = to_text(pkt)
        self.assertLessEqual(len(text), 40)
        hdr, toks, _ = unpack_envelope_v2(from_text(text), secrets_by_key_id={1: key}, expected_dst_node_id=0x1001,
                                          replay_tracker=ReplayTracker(), allowed_src_by_key_id={1: [0x2001]})
        self.assertEqual((hdr.ctr, toks), (7, ["f", "green", "mora", "D2"]))


if __name__ == "__main__":
    unittest.main()
