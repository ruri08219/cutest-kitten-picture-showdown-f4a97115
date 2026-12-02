"""Cutest Kitten Picture Showdown entry.

Writes the AI-generated cute kitten picture (entry.png, shipped in this
repository) to /output/entry.png, after verifying it against the
competition gate: a whole PNG, at most 1 MiB (1,048,576 bytes) and at
most 1024 by 1024 pixels. "Whole" is proven by walking the PNG chunk
chain from the first chunk after the magic bytes through to the IEND
chunk, which must be the final 12 bytes with no trailing garbage.

Standard library only: hashlib, pathlib, shutil, struct, sys.
"""

import hashlib
import pathlib
import shutil
import struct
import sys

SOURCE = pathlib.Path(__file__).resolve().parent / "entry.png"
DEST = pathlib.Path("/output/entry.png")
MAX_BYTES = 1_048_576
MAX_SIDE = 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def png_dimensions(data: bytes) -> tuple:
    """Return (width, height) parsed from the PNG IHDR chunk."""
    if data[:8] != PNG_MAGIC:
        raise ValueError("not a PNG file (bad magic bytes)")
    if len(data) < 33:
        raise ValueError("file too short to hold an IHDR chunk")
    if data[12:16] != b"IHDR":
        raise ValueError("first chunk is not IHDR")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def verify_png_whole(data: bytes) -> None:
    """Walk the PNG chunk chain from IHDR through IEND.

    Proves the file is whole end-to-end: every chunk's length must stay
    inside the file, the IEND chunk must be present as the final 12
    bytes, and any trailing garbage after IEND is rejected.
    """
    offset = 8  # past the magic bytes
    seen_iend = False
    while offset < len(data):
        if offset + 8 > len(data):
            raise ValueError("truncated chunk header")
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        chunk_type = data[offset + 4:offset + 8]
        end = offset + 12 + length
        if end > len(data):
            raise ValueError(
                f"truncated {chunk_type.decode('latin-1')} chunk")
        if chunk_type == b"IEND":
            if length != 0:
                raise ValueError("IEND chunk must be empty")
            if end != len(data):
                raise ValueError("trailing garbage after IEND chunk")
            seen_iend = True
            offset = end
            break
        offset = end
    if not seen_iend:
        raise ValueError("missing IEND chunk: file is truncated")


def main() -> int:
    if not SOURCE.is_file():
        print(f"missing source image: {SOURCE}", file=sys.stderr)
        return 1
    data = SOURCE.read_bytes()
    if len(data) > MAX_BYTES:
        print(f"image too large: {len(data)} bytes > {MAX_BYTES}",
              file=sys.stderr)
        return 1
    try:
        width, height = png_dimensions(data)
        verify_png_whole(data)
    except ValueError as exc:
        print(f"invalid PNG: {exc}", file=sys.stderr)
        return 1
    if width > MAX_SIDE or height > MAX_SIDE:
        print(f"image too big: {width}x{height} > {MAX_SIDE}x{MAX_SIDE}",
              file=sys.stderr)
        return 1
    DEST.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SOURCE, DEST)
    written = DEST.read_bytes()
    if hashlib.sha256(written).hexdigest() != hashlib.sha256(data).hexdigest():
        print("copy verification failed: sha256 mismatch", file=sys.stderr)
        return 1
    print(f"wrote {DEST} ({width}x{height}, {len(data)} bytes, "
          f"sha256 {hashlib.sha256(data).hexdigest()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
