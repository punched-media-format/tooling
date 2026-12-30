"""Checks PMF files against the Punched Media Format specification."""
import re
import struct
import zlib
from datetime import datetime

SIGNATURE = b"\x89PMF\r\n\x1a\n"
HEADER_SIZE = 32
METADATA_LINE = re.compile(r"([a-z0-9-]+): ((?:[^\\\x00-\x1f\x7f-\x9f]|\\\\|\\n)*)")
STRING_KEYS = {"title", "medium", "identifier", "capture-device", "capture-software"}
DATETIME_KEYS = {"capture-date"}
RFC3339 = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:)([0-9]{2})(?:\.[0-9]+)?"
                     r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", re.IGNORECASE)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(data):
    """Return the punched positions as cards of frames, or raise ValueError.

    Continuous media is returned as a single card.
    """
    require(len(data) >= HEADER_SIZE, "truncated header")
    major, _minor, reserved, bits, columns, frame_count, meta_size, crc = (
        struct.unpack("<BBHHHQII", data[8:HEADER_SIZE]))
    require(data[:8] == SIGNATURE, "bad signature")
    require(major == 0, "unsupported major version")
    require(reserved == 0, "reserved field is not 0")
    require(bits >= 1, "bits per frame is 0")
    require(columns == 0 or frame_count % columns == 0,
            "frame count is not a multiple of columns per card")

    frame_size = (bits + 7) // 8
    data_start = HEADER_SIZE + meta_size
    expected_size = data_start + frame_count * frame_size
    require(len(data) == expected_size, "file size does not match header")
    require(zlib.crc32(data[:28] + bytes(4) + data[HEADER_SIZE:]) == crc, "CRC mismatch")
    check_metadata(data[HEADER_SIZE:data_start])

    def read_frames(offset, count):
        frames = []
        for start in range(offset, offset + count * frame_size, frame_size):
            value = int.from_bytes(data[start:start + frame_size], "little")
            require(value >> bits == 0, "unused bits are set")
            frames.append([i + 1 for i in range(bits) if value >> i & 1])
        return frames

    if not columns:
        return [read_frames(data_start, frame_count)]

    return [read_frames(data_start + card * columns * frame_size, columns)
            for card in range(frame_count // columns)]


def check_metadata(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("metadata is not UTF-8") from error
    require(text == "" or text.endswith("\n"), "metadata does not end with LF")
    for line in text.split("\n")[:-1]:
        entry = METADATA_LINE.fullmatch(line)
        require(entry, f"bad metadata line: {line!r}")
        key, value = entry.groups()
        if key in STRING_KEYS:
            require("\\n" not in value.replace("\\\\", ""), f"line break in {key}")
        elif key in DATETIME_KEYS:
            require(is_rfc3339(value), f"{key} is not an RFC 3339 date and time: {value!r}")


def is_rfc3339(value):
    match = RFC3339.fullmatch(value)
    if not match:
        return False
    start, seconds = match.groups()
    if seconds == "60":  # RFC 3339 allows leap seconds; datetime does not.
        seconds = "59"
    try:
        datetime.fromisoformat(start.upper() + seconds)
    except ValueError:
        return False
    return True


def listing_bytes(text):
    """Return the bytes in a hex listing, ignoring everything after each '#'."""
    return bytes.fromhex(" ".join(line.split("#")[0] for line in text.splitlines()))
