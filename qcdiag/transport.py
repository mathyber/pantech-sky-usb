"""Qualcomm DIAG transport: HDLC framing over a USB bulk interface (WinUSB/libusb).

Generic: the caller says which device and interface carry DIAG (see models/).
"""
import time

import libusb_package
import usb.core
import usb.util

# Error replies any DIAG command may get instead of its own code.
BAD_CMD, BAD_PARAMS, BAD_LEN, BAD_MODE, BAD_SEC_MODE = 0x13, 0x14, 0x15, 0x18, 0x47
ERROR_CODES = {BAD_CMD, BAD_PARAMS, BAD_LEN, BAD_MODE, BAD_SEC_MODE}


class DiagError(RuntimeError):
    pass


def crc16_x25(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return crc ^ 0xFFFF


def hdlc_encode(payload: bytes) -> bytes:
    crc = crc16_x25(payload)
    out = bytearray()
    for b in payload + bytes([crc & 0xFF, crc >> 8]):
        if b in (0x7D, 0x7E):
            out += bytes([0x7D, b ^ 0x20])
        else:
            out.append(b)
    out.append(0x7E)
    return bytes(out)


def hdlc_decode(frame: bytes) -> bytes:
    out = bytearray()
    esc = False
    for b in frame.rstrip(b"\x7e"):
        if esc:
            out.append(b ^ 0x20)
            esc = False
        elif b == 0x7D:
            esc = True
        else:
            out.append(b)
    if len(out) < 3:
        raise DiagError(f"short frame {frame.hex(' ')}")
    payload, crc = bytes(out[:-2]), out[-2] | (out[-1] << 8)
    if crc16_x25(payload) != crc:
        raise DiagError(f"bad CRC in frame {frame.hex(' ')}")
    return payload


assert hdlc_encode(b"\x00") == bytes.fromhex("0078f07e")


def find_devices(vid, pids):
    """All connected USB devices with this VID and one of these PIDs."""
    backend = libusb_package.get_libusb1_backend()
    return [d for d in usb.core.find(find_all=True, idVendor=vid, backend=backend)
            if d.idProduct in pids]


class Diag:
    """One DIAG channel: a USB interface with one bulk IN and one bulk OUT endpoint."""

    def __init__(self, device, interface: int):
        self.dev, self.interface = device, interface
        intf = device.get_active_configuration()[(interface, 0)]
        out = usb.util.ENDPOINT_OUT
        self.ep_out = usb.util.find_descriptor(
            intf, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == out)
        self.ep_in = usb.util.find_descriptor(
            intf, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) != out)
        if self.ep_in is None or self.ep_out is None:
            raise DiagError(f"interface {interface} has no bulk IN/OUT pair")
        usb.util.claim_interface(device, interface)
        self._rx = bytearray()
        self.drain()

    def close(self):
        usb.util.release_interface(self.dev, self.interface)
        usb.util.dispose_resources(self.dev)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def drain(self):
        self._rx.clear()
        try:
            while True:
                self.ep_in.read(16384, timeout=100)
        except usb.core.USBTimeoutError:
            pass

    def _frame(self, timeout):
        deadline = time.time() + timeout
        while b"\x7e" not in self._rx:
            left = deadline - time.time()
            if left <= 0:
                raise TimeoutError("no DIAG reply")
            try:
                self._rx += bytes(self.ep_in.read(16384, timeout=max(1, int(left * 1000))))
            except usb.core.USBTimeoutError:
                raise TimeoutError("no DIAG reply") from None
        end = self._rx.index(b"\x7e") + 1
        frame = bytes(self._rx[:end])
        del self._rx[:end]
        return frame

    def request(self, payload: bytes, timeout=2.0) -> bytes:
        """Send one DIAG packet; return the reply with the same command code or an error code."""
        self.ep_out.write(hdlc_encode(payload), timeout=1000)
        deadline = time.time() + timeout
        while True:
            frame = self._frame(max(0.05, deadline - time.time()))
            if frame == b"\x7e":
                continue
            reply = hdlc_decode(frame)
            if reply[0] == payload[0] or reply[0] in ERROR_CODES:
                return reply
            if time.time() > deadline:
                raise TimeoutError(f"no matching reply, last {reply.hex(' ')}")
