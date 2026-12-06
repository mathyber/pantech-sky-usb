"""Qualcomm legacy filesystem access over DIAG (DIAG_FS_OP_F, command 0x59).

Read-only by design: directory iteration, file reads and free space. The write,
delete, mkdir and format operations exist in the protocol and are deliberately
not implemented.

Formats (verified on Pantech IM-U590S, firmware S0189123):
  free space   59 0C                     -> 59 0C status u32
  iterate      59 0A|0B u32 seq name     -> +2 status, +3 u32 seq, +15 u32 size,
                                            +24 name length, +25 full path;
                                            status 0x1C ends the listing
  read         59 04 00 name             -> status seq more u32 total u16 n data
               59 04 seq                 -> status seq more u16 n data
                                            (seq wraps 255 -> 1; 0 starts a new file)
  name         u8 length incl. NUL, bytes, NUL
The one-reply listings (ops 2/3) are not used: they silently truncate (~263 bytes).
"""
import struct

from .transport import BAD_SEC_MODE

FS_OP = 0x59
OP_READ, OP_ITER_DIRS, OP_ITER_FILES, OP_SPACE = 0x04, 0x0A, 0x0B, 0x0C
ITER_DONE = 0x1C
STATUS = {1: "fail", 2: "busy", 3: "file not open", 4: "file open", 6: "no such file",
          8: "no such directory", 0x0E: "access denied"}


class FsError(OSError):
    """The phone answered, but refused or failed the operation."""


class LegacyFs:
    def __init__(self, diag, encoding="cp949"):
        # surrogateescape: a name read from the phone can be sent back byte for byte
        self.d, self.enc = diag, (encoding, "surrogateescape")

    def name(self, path: str) -> bytes:
        b = path.encode(*self.enc) + b"\0"
        if len(b) > 255:
            raise ValueError(f"path too long: {path}")
        return bytes([len(b)]) + b

    def _request(self, body: bytes) -> bytes:
        r = self.d.request(bytes([FS_OP]) + body, timeout=5)
        if r[0] == BAD_SEC_MODE:
            raise FsError("filesystem access is locked (bad security mode)")
        if r[0] != FS_OP:
            raise FsError(f"DIAG error reply {r.hex(' ')}")
        return r

    def _op(self, op: int, body: bytes) -> bytes:
        r = self._request(bytes([op]) + body)
        if r[2]:
            raise FsError(r[2], STATUS.get(r[2], f"status {r[2]}"))
        return r

    def _iter(self, op, path):
        seq = 0
        while True:
            r = self._request(bytes([op]) + struct.pack("<I", seq) + self.name(path))
            if r[2] == ITER_DONE:
                return
            if r[2]:
                raise FsError(r[2], STATUS.get(r[2], f"status {r[2]}"))
            size, n = struct.unpack_from("<I", r, 15)[0], r[24]
            yield r[25:25 + n].rstrip(b"\0").decode(*self.enc), size
            seq += 1

    def entries(self, path):
        """Return ([subdirectory paths], [(file path, size)])."""
        return [p for p, _ in self._iter(OP_ITER_DIRS, path)], list(self._iter(OP_ITER_FILES, path))

    def listdir(self, path):
        dirs, files = self.entries(path)
        return dirs, [p for p, _ in files]

    def exists_dir(self, path) -> bool:
        try:
            next(self._iter(OP_ITER_DIRS, path), None)
            return True
        except FsError:
            try:
                next(self._iter(OP_ITER_FILES, path), None)
                return True
            except FsError:
                return False

    def free_space(self) -> int:
        return struct.unpack_from("<I", self._op(OP_SPACE, b""), 3)[0]

    def read(self, path, progress=None) -> bytes:
        r = self._op(OP_READ, b"\0" + self.name(path))
        more = r[4]
        total, n = struct.unpack_from("<IH", r, 5)
        data = bytearray(r[11:11 + n])
        seq = 0
        while more:
            seq = seq + 1 if seq < 255 else 1
            r = self._op(OP_READ, bytes([seq]))
            if r[3] != seq:
                raise FsError(f"sequence mismatch reading {path}: {r[3]} != {seq}")
            more = r[4]
            n = struct.unpack_from("<H", r, 5)[0]
            data += r[7:7 + n]
            if progress:
                progress(len(data), total)
        if len(data) != total:
            raise FsError(f"{path}: got {len(data)} of {total} bytes")
        return bytes(data)

    def walk(self, top, on_error=None):
        """Yield (dir, subdirs, [(file, size)]) depth-first."""
        stack = [top]
        while stack:
            d = stack.pop()
            try:
                dirs, files = self.entries(d)
            except FsError as e:
                if on_error:
                    on_error(d, e)
                continue
            yield d, dirs, files
            stack.extend(reversed(dirs))
