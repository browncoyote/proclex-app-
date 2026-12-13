import unittest

from proclex_core import ProclexError
from proclex_engine import NodeState, execute_directive
from proclex_gpio import gpio_write_for, to_radio_write, want_config

# Fixtures produced by the official Meshtastic protobuf classes (tools/verify_meshtastic_proto.py re-checks them).
FIXTURE_PIN4_ON = "0a1c15589097281801220a08021206080110101810353412000048035001"
FIXTURE_PIN40_ON_PIN3_OFF = "0a2415efbeadde2214080212100801108880808080201880808080802035ffffffff48035001"


class TestGpioEncoding(unittest.TestCase):
    def test_matches_official_protobuf_fixtures(self) -> None:
        self.assertEqual(to_radio_write(0x28979058, 1, 0x10, 0x10, 0x1234).hex(), FIXTURE_PIN4_ON)
        self.assertEqual(to_radio_write(0xDEADBEEF, 0, (1 << 40) | (1 << 3), 1 << 40, 0xFFFFFFFF).hex(), FIXTURE_PIN40_ON_PIN3_OFF)

    def test_want_config_handshake(self) -> None:
        self.assertEqual(want_config(1).hex(), "1801")
        self.assertEqual(want_config(300).hex(), "18ac02")

    def test_rejects_out_of_range_inputs(self) -> None:
        for args in ((0, 1, 1, 1, 1), (1, 8, 1, 1, 1), (1, 1, 0, 0, 1), (1, 1, 1, 2, 1), (1, 1, 1, 1, 0), (1 << 32, 1, 1, 1, 1), (1, 1, 1 << 64, 1, 1)):
            with self.subTest(args=args), self.assertRaises(ProclexError):
                to_radio_write(*args)


class TestPinMapping(unittest.TestCase):
    PINS = {"sig": 4, "tx": 5, "kish": 6}

    def run_directive(self, text: str, **state):
        s = NodeState(**state)
        execute_directive(s, text.split())
        return s

    def test_value_follows_assigned_flags(self) -> None:
        s = self.run_directive("sig & tx -neg", tx_active=True)
        mask, value, unmapped = gpio_write_for(s, self.PINS, ["sig", "tx"])
        self.assertEqual((mask, value, unmapped), ((1 << 4) | (1 << 5), 1 << 4, []))

    def test_halt_maps_high_and_unhalt_low(self) -> None:
        self.assertEqual(gpio_write_for(self.run_directive("kish"), self.PINS, ["kish"])[:2], (1 << 6, 1 << 6))
        self.assertEqual(gpio_write_for(self.run_directive("kish -neg", halted=False), self.PINS, ["kish"])[:2], (1 << 6, 0))

    def test_unmapped_flags_are_reported_not_written(self) -> None:
        s = self.run_directive("rx & sig")
        self.assertEqual(gpio_write_for(s, self.PINS, ["rx", "sig"]), (1 << 4, 1 << 4, ["rx"]))
        self.assertEqual(gpio_write_for(s, {}, ["rx"]), (0, 0, ["rx"]))

    def test_non_flag_tokens_are_ignored_and_bad_pins_rejected(self) -> None:
        self.assertEqual(gpio_write_for(NodeState(), self.PINS, ["mora", "wait"]), (0, 0, []))
        for bad in (-1, 64, "4", 4.0, True):
            with self.subTest(pin=bad), self.assertRaises(ProclexError):
                gpio_write_for(NodeState(), {"sig": bad}, ["sig"])


if __name__ == "__main__":
    unittest.main()
