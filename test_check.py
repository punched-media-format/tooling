import os
import struct
import unittest
import zlib
from pathlib import Path

from check import check, listing_bytes

# The example files live in the specification repository.
EXAMPLES = Path(os.environ.get(
    "PMF_EXAMPLES",
    Path(__file__).resolve().parent.parent / "punched-media-format" / "examples"))


def build(reserved=0, n=5, frames=0, meta=b"", data=b"", major=0, minor=1, columns=0):
    head = b"\x89PMF\r\n\x1a\n" + struct.pack(
        "<BBHHHQI", major, minor, reserved, n, columns, frames, len(meta))
    crc = zlib.crc32(head + bytes(4) + meta + data)
    return head + struct.pack("<I", crc) + meta + data


class AcceptTest(unittest.TestCase):
    def test_empty_roll(self):
        self.assertEqual(check(build()), [[]])

    def test_later_minor_version(self):
        self.assertEqual(check(build(minor=2)), [[]])

    def test_continuous_frames(self):
        self.assertEqual(check(build(frames=2, data=b"\x00\x1f")), [[[], [1, 2, 3, 4, 5]]])

    def test_position_1_is_least_significant_bit(self):
        data = build(n=12, frames=1, columns=1, data=b"\x09\x00")
        self.assertEqual(check(data), [[[1, 4]]])

    def test_frames_are_split_into_cards(self):
        data = build(frames=4, columns=2, data=b"\x01\x02\x04\x08")
        self.assertEqual(check(data), [[[1], [2]], [[3], [4]]])

    def test_empty_stack(self):
        self.assertEqual(check(build(columns=80)), [])

    def test_three_byte_frame(self):
        self.assertEqual(check(build(n=18, frames=1, data=bytes.fromhex("010002"))), [[[1, 18]]])

    def test_metadata_escapes(self):
        self.assertEqual(check(build(meta=b"notes: a\\nb\\\\c\n")), [[]])

    def test_metadata_types(self):
        for entry in ("title: Caf\u00e9 \u6253\u5b54", "title: C:\\\\new", "title: ", "my-key: a\\nb",
                      "position-1: a\\nb", "frame-order: a\\nb", "card-order: a\\nb",
                      "capture-date: 2026-12-31T09:30:00Z",
                      "capture-date: 2026-12-31T09:30:00+10:00",
                      "capture-date: 2026-12-31T09:30:00.25-00:00",
                      "capture-date: 2026-12-31t09:30:00z",
                      "capture-date: 2016-12-31T23:59:60Z"):
            with self.subTest(entry=entry):
                self.assertEqual(check(build(meta=f"{entry}\n".encode())), [[]])


class RejectTest(unittest.TestCase):
    def rejects(self, data, reason):
        with self.assertRaisesRegex(ValueError, reason):
            check(data)

    def test_truncated_header(self):
        self.rejects(build()[:20], "header")

    def test_signature(self):
        self.rejects(b"\x09" + build()[1:], "signature")

    def test_crc(self):
        good = build()
        self.rejects(good[:31] + bytes([good[31] ^ 1]), "CRC")

    def test_major_version(self):
        self.rejects(build(major=1), "version")

    def test_reserved_field(self):
        for reserved in (1, 0x8000):
            with self.subTest(reserved=reserved):
                self.rejects(build(reserved=reserved), "reserved")

    def test_zero_bits_per_frame(self):
        self.rejects(build(n=0), "bits per frame")

    def test_huge_frame_count(self):
        self.rejects(build(frames=2**63), "size")

    def test_trailing_bytes(self):
        self.rejects(build(frames=1, data=b"\x00\x00"), "size")

    def test_unused_bits_set(self):
        self.rejects(build(frames=1, data=b"\x20"), "unused")

    def test_truncated_second_card(self):
        self.rejects(build(frames=4, columns=2, data=b"\0" * 3), "size")

    def test_frame_count_must_be_a_multiple_of_columns(self):
        self.rejects(build(frames=3, columns=2, data=b"\0" * 3),
                     "frame count")

    def test_bad_metadata(self):
        for meta in (b"note: x", b"Note: x\n", b"note:x\n", b"note: \\t\n",
                     b"note: \xff\n", b"\xef\xbb\xbfnote: x\n"):
            with self.subTest(meta=meta):
                self.rejects(build(meta=meta), "metadata")

    def test_control_characters_in_metadata(self):
        for character in ("\0", "\t", "\r", "\x7f", "\x85"):
            with self.subTest(character=character):
                self.rejects(build(meta=f"notes: a{character}\n".encode()), "metadata")

    def test_line_break_in_string(self):
        self.rejects(build(meta=b"title: a\\nb\n"), "title")

    def test_bad_date(self):
        for value in ("", "2026", "2026-12-31", "2026-02-30T09:30:00Z", "2026-12-31T09:30:00",
                      "2026-12-31T09:30Z", "2026-12-31 09:30:00Z", "2026-12-31T25:00:00Z",
                      "2026-12-31T09:30:00+1000", "2026-12-31T09:30:00+24:00"):
            with self.subTest(value=value):
                self.rejects(build(meta=f"capture-date: {value}\n".encode()), "capture-date")


class ListingTest(unittest.TestCase):
    def test_comments_are_ignored(self):
        self.assertEqual(listing_bytes("00 1F # two\n# none\n14\n"), b"\x00\x1f\x14")


@unittest.skipUnless(EXAMPLES.is_dir(), f"no example files at {EXAMPLES}; set PMF_EXAMPLES")
class ExampleFilesTest(unittest.TestCase):
    def check_example(self, name, holes):
        data = (EXAMPLES / f"{name}.pmf").read_bytes()
        listing = (EXAMPLES / f"{name}.hex").read_text(encoding="utf-8")
        self.assertEqual(listing_bytes(listing), data)
        self.assertEqual(check(data), holes)

    def test_tape(self):
        self.check_example("tape", [[[], [], [1, 2, 3, 4, 5], [3, 5], [2, 3], [], []]])

    def test_cards(self):
        self.check_example("cards", [[[1, 4], [1, 5], [1, 6]], [[12], [], [2]]])


if __name__ == "__main__":
    unittest.main()
