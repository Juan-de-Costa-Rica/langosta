"""The first picture of a GIF, as a small GIF of its own.

A GIF is one file with all its pictures in a row, so its start is enough. The rest is never fetched.
"""

CHUNK = 16 * 1024
MAX_BYTES = 8 * 1024 * 1024
EXTENSION, PICTURE, END = 0x21, 0x2C, b"\x3b"


def first_picture(read):
    """The still from `read(size)`, which hands out the file piece by piece. Raises ValueError if that is no whole GIF picture."""
    data = bytearray()

    def need(size):
        while len(data) < size:
            piece = read(CHUNK)
            if not piece or len(data) > MAX_BYTES:
                raise ValueError("no whole picture")
            data.extend(piece)

    def colors(flags):
        return 3 * 2 ** ((flags & 7) + 1) if flags & 0x80 else 0

    def after_blocks(at):
        """Where a chain of blocks ends: each starts with its size, and an empty one is the last."""
        while True:
            need(at + 1)
            size = data[at]
            at += 1 + size
            if not size:
                return at

    need(13)
    if data[:3] != b"GIF":
        raise ValueError("not a GIF")
    at = 13 + colors(data[10])
    while True:
        need(at + 1)
        if data[at] == EXTENSION:
            at = after_blocks(at + 2)
        elif data[at] == PICTURE:
            need(at + 10)
            end = after_blocks(at + 10 + colors(data[at + 9]) + 1)
            need(end)
            return bytes(data[:end]) + END
        else:
            raise ValueError("no picture")
