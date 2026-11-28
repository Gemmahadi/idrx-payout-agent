"""Tests for the ERC-8021 attribution suffix.

The expected bytes are the reference SDK (@celo/attribution-tags)
outputs, captured 2026-11-29:
  node -e "require('@celo/attribution-tags').toDataSuffix('celo_c3ece60ffbbf')"
  -> 0x63656c6f5f633365636536306666626266110080218021802180218021802180218021
  node -e "...toDataSuffix(['idrx_payout_agent','celo_c3ece60ffbbf'])"
  -> 0x696472785f7061796f75745f6167656e742c63656c6f5f633365636536306666626266230080218021802180218021802180218021
Run: python -m pytest tests/  (or python -m unittest discover -s tests)
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agent import attribution  # noqa: E402

SDK_SINGLE = (
    "0x63656c6f5f633365636536306666626266110080218021802180218021802180218021"
)
SDK_MULTI = (
    "0x696472785f7061796f75745f6167656e742c63656c6f5f633365636536306666626266"
    "230080218021802180218021802180218021"
)


class TestAttribution(unittest.TestCase):
    def test_single_code_matches_sdk(self):
        self.assertEqual(
            "0x" + attribution.suffix_for_code("celo_c3ece60ffbbf").hex(),
            SDK_SINGLE,
        )

    def test_multi_code_matches_sdk(self):
        self.assertEqual(
            "0x"
            + attribution.suffix_for_codes(
                ["idrx_payout_agent", "celo_c3ece60ffbbf"]
            ).hex(),
            SDK_MULTI,
        )

    def test_tag_data_appends_suffix(self):
        data = "0xa9059cbb" + "00" * 64
        tagged = attribution.tag_data(data)
        self.assertTrue(tagged.startswith(data))
        self.assertTrue(tagged.endswith(SDK_SINGLE[2:]))

    def test_parse_suffix_round_trip(self):
        tagged = attribution.tag_data("0xa9059cbb" + "00" * 64)
        self.assertEqual(
            attribution.parse_suffix(tagged),
            {"codes": ["celo_c3ece60ffbbf"], "schema_id": 0},
        )

    def test_parse_suffix_none_without_tag(self):
        self.assertIsNone(attribution.parse_suffix("0xa9059cbb" + "00" * 64))

    def test_invalid_code_rejected(self):
        with self.assertRaises(ValueError):
            attribution.suffix_for_code("UPPERCASE-not-allowed")


if __name__ == "__main__":
    unittest.main()
