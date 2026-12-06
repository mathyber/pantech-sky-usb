"""Pantech MTC service protocol (DIAG command 0xF0): screen readout and touch injection.

Found in the IM-U590S firmware (mtcdiag_proc -> MTCProcPkt). All numbers u16 LE:
  F0 00 00                    screen info -> F0 00 00 width height bpp
  F0 01 00 x y w h            screen region -> 0x14-byte header (incl. RGB masks) + pixels
  F0 03 a b                   key event (key codes not mapped yet)
  F0 04 00 type x y           touch; the reply echoes the request
Touch types handled by MTCTouchEvent, which feeds the touchscreen driver's pen
queue (the UI cannot tell it from a finger):
  2  tap: pen down, 100 ms, pen up
  4  pen down at (x, y); remembers point and time
  5  release at (x, y): moves there if >= 5 px away, long-press events by time, pen up
"""
import struct

from qcdiag.transport import BAD_CMD

MTC = 0xF0
TAP, PEN_DOWN, PEN_RELEASE = 2, 4, 5
HEADER = 0x14


class MtcNotSupported(RuntimeError):
    pass


class Mtc:
    def __init__(self, diag):
        self.d = diag
        self.width, self.height, self.bpp = self.screen_info()

    def screen_info(self):
        r = self.d.request(bytes([MTC, 0x00, 0x00]))
        if r[0] == BAD_CMD or r[0] != MTC or len(r) < 8:
            raise MtcNotSupported(f"this firmware does not answer Pantech MTC (reply {r.hex(' ')})")
        w, h = struct.unpack_from("<HH", r, 3)
        return w, h, r[7]

    def read_screen(self, x=0, y=0, w=None, h=None) -> bytes:
        """Raw pixels of a region (RGB565 when bpp == 16)."""
        w, h = w or self.width, h or self.height
        r = self.d.request(bytes([MTC, 0x01, 0x00]) + struct.pack("<4H", x, y, w, h), timeout=5)
        expected = HEADER + w * h * self.bpp // 8
        if r[0] != MTC or len(r) != expected:
            raise RuntimeError(f"bad screen reply: {len(r)} bytes, expected {expected}")
        return r[HEADER:]

    def touch(self, kind: int, x: int, y: int):
        r = self.d.request(bytes([MTC, 0x04, 0x00, kind]) + struct.pack("<2H", x, y))
        if r[0] != MTC:
            raise RuntimeError(f"touch rejected: {r.hex(' ')}")

    def tap(self, x, y):
        self.touch(TAP, x, y)
