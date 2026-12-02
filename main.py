"""Cutest Kitten Picture Showdown — entry program.

The kitten picture ships in this repository as entry.png. Running this
program copies it to /output/entry.png, but only after the picture has
passed the competition gate locally: it must be a complete PNG, no
larger than 1 MiB (1,048,576 bytes), and no side longer than 1024
pixels. Completeness is checked twice over: the chunk chain is walked
from the signature to the IEND chunk (which must close the file with
nothing after it), and every chunk's CRC is recomputed with zlib and
compared against the CRC stored in the file, so a flipped byte
anywhere in the picture is caught before it is published.

Only the Python standard library is used: hashlib, pathlib, shutil,
struct, sys and zlib.
"""

import hashlib
import pathlib
import shutil
import struct
import sys
import zlib

IMAGE = pathlib.Path(__file__).resolve().parent / "entry.png"
OUTPUT = pathlib.Path("/output/entry.png")
SIZE_LIMIT = 1_048_576
SIDE_LIMIT = 1024
SIGNATURE = b"\x89PNG\r\n\x1a\n"


class GateError(Exception):
    """Raised when the shipped picture fails the competition gate."""


def read_header(blob: bytes) -> tuple:
    """Check the PNG signature and IHDR chunk; return (width, height)."""
    if blob[:8] != SIGNATURE:
        raise GateError("bad PNG signature")
    if len(blob) < 33:
        raise GateError("file ends before the IHDR chunk")
    if blob[12:16] != b"IHDR":
        raise GateError("first chunk after the signature is not IHDR")
    width, height = struct.unpack(">II", blob[16:24])
    if width == 0 or height == 0:
        raise GateError("IHDR declares a zero-sized picture")
    return width, height


def walk_and_check(blob: bytes) -> None:
    """Walk every chunk to IEND and verify each chunk's CRC.

    A chunk is length (4 bytes) + type (4 bytes) + data + CRC (4
    bytes). The CRC covers the type and data bytes. The walk rejects
    a chunk that runs past the end of the file, a non-empty IEND, any
    bytes after IEND, and a file with no IEND at all.
    """
    pos = 8  # skip the signature
    closed = False
    while pos < len(blob):
        if pos + 8 > len(blob):
            raise GateError("chunk header cut off mid-file")
        size = struct.unpack(">I", blob[pos:pos + 4])[0]
        kind = blob[pos + 4:pos + 8]
        tail = pos + 12 + size
        if tail > len(blob):
            raise GateError(f"chunk {kind.decode('latin-1')} runs past EOF")
        stored_crc = struct.unpack(">I", blob[pos + 8 + size:tail])[0]
        actual_crc = zlib.crc32(blob[pos + 4:pos + 8 + size]) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            raise GateError(
                f"chunk {kind.decode('latin-1')} fails its CRC check")
        if kind == b"IEND":
            if size != 0:
                raise GateError("IEND chunk carries data")
            if tail != len(blob):
                raise GateError("bytes found after the IEND chunk")
            closed = True
            break
        pos = tail
    if not closed:
        raise GateError("no IEND chunk: picture is cut off")


def publish() -> int:
    """Verify the shipped picture and publish it to /output/entry.png."""
    if not IMAGE.is_file():
        print(f"shipped picture missing: {IMAGE}", file=sys.stderr)
        return 1
    blob = IMAGE.read_bytes()
    if len(blob) > SIZE_LIMIT:
        print(f"picture is {len(blob)} bytes, over the {SIZE_LIMIT} limit",
              file=sys.stderr)
        return 1
    try:
        width, height = read_header(blob)
        walk_and_check(blob)
    except GateError as problem:
        print(f"picture fails the gate: {problem}", file=sys.stderr)
        return 1
    if width > SIDE_LIMIT or height > SIDE_LIMIT:
        print(f"picture is {width}x{height}, over the {SIDE_LIMIT} side limit",
              file=sys.stderr)
        return 1
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(IMAGE, OUTPUT)
    digest = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    if digest != hashlib.sha256(blob).hexdigest():
        print("published copy differs from the shipped picture",
              file=sys.stderr)
        return 1
    print(f"published {OUTPUT} ({width}x{height}, {len(blob)} bytes, "
          f"sha256 {digest})")
    return 0


def main() -> int:
    return publish()


if __name__ == "__main__":
    raise SystemExit(main())
