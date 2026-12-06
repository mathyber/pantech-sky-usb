"""Live phone screen on the PC; the mouse works as the touchscreen (Pantech MTC).

Mouse: a short click is a tap; holding (>300 ms) or dragging (>5 px) puts the pen
down at the press point and releases it at the release point (swipe / long press).

usage: python -m apps.remote_touch [--scale N]
"""
import argparse
import queue
import threading
import time
import tkinter as tk

import numpy as np

from models import connect
from pantech.mtc import PEN_DOWN, PEN_RELEASE, TAP, Mtc

HOLD_MS, DRAG_PX = 300, 5


def rgb565_to_ppm(px: bytes, w: int, h: int) -> bytes:
    a = np.frombuffer(px, dtype="<u2").reshape(h, w)
    rgb = np.empty((h, w, 3), dtype=np.uint8)
    rgb[..., 0] = (a >> 11) << 3 | (a >> 13)
    rgb[..., 1] = ((a >> 5) & 0x3F) << 2 | ((a >> 9) & 3)
    rgb[..., 2] = (a & 0x1F) << 3 | ((a >> 2) & 7)
    return f"P6 {w} {h} 255\n".encode() + rgb.tobytes()


class Link(threading.Thread):
    """Owns the DIAG connection: sends queued touches first, otherwise grabs frames."""

    def __init__(self):
        super().__init__(daemon=True)
        self.touches = queue.Queue()
        self.frames = queue.Queue(maxsize=1)
        self.status = "connecting…"
        self.size = (240, 400)
        self.stop = threading.Event()

    def run(self):
        while not self.stop.is_set():
            try:
                profile, diag = connect()
                with diag:
                    mtc = Mtc(diag)
                    if mtc.bpp != 16:
                        raise RuntimeError(f"{mtc.bpp} bpp screens are not supported yet")
                    w, h = self.size = (mtc.width, mtc.height)
                    self.status = f"{profile.model}: {w}×{h}"
                    t0, n = time.time(), 0
                    while not self.stop.is_set():
                        while not self.touches.empty():
                            mtc.touch(*self.touches.get())
                        px = mtc.read_screen()
                        try:
                            self.frames.get_nowait()
                        except queue.Empty:
                            pass
                        self.frames.put(px)
                        n += 1
                        if time.time() - t0 >= 2:
                            self.status = f"{profile.model}: {w}×{h}, {n / (time.time() - t0):.1f} fps"
                            t0, n = time.time(), 0
            except Exception as e:  # unplugged, driver, timeouts, other window: retry
                self.status = f"error: {e} — retrying"
                time.sleep(1)


class App:
    def __init__(self, root, scale):
        self.root, self.scale = root, scale
        self.link = Link()
        w, h = self.link.size
        root.title("pantech-sky-usb — remote touch")
        self.canvas = tk.Canvas(root, width=w * scale, height=h * scale, bg="black",
                                highlightthickness=0, cursor="hand2")
        self.canvas.pack()
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.status = tk.Label(root, anchor="w")
        self.status.pack(fill="x")
        self.photo = None
        self.press = None  # (x, y, pen_is_down)
        self.hold_job = None
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.link.start()
        self.tick()

    def phone_xy(self, event):
        w, h = self.link.size
        return (min(max(event.x // self.scale, 0), w - 1),
                min(max(event.y // self.scale, 0), h - 1))

    def pen_down(self):
        if self.press and not self.press[2]:
            x, y, _ = self.press
            self.press = (x, y, True)
            self.link.touches.put((PEN_DOWN, x, y))
            self.canvas.config(cursor="fleur")

    def on_press(self, event):
        x, y = self.phone_xy(event)
        self.press = (x, y, False)
        self.hold_job = self.root.after(HOLD_MS, self.pen_down)

    def on_motion(self, event):
        if self.press and not self.press[2]:
            x, y = self.phone_xy(event)
            if abs(x - self.press[0]) > DRAG_PX or abs(y - self.press[1]) > DRAG_PX:
                self.pen_down()

    def on_release(self, event):
        if self.hold_job:
            self.root.after_cancel(self.hold_job)
            self.hold_job = None
        if not self.press:
            return
        x, y = self.phone_xy(event)
        if self.press[2]:
            self.link.touches.put((PEN_RELEASE, x, y))
        else:
            self.link.touches.put((TAP, self.press[0], self.press[1]))
        self.press = None
        self.canvas.config(cursor="hand2")

    def tick(self):
        try:
            px = self.link.frames.get_nowait()
        except queue.Empty:
            px = None
        if px is not None:
            w, h = self.link.size
            photo = tk.PhotoImage(data=rgb565_to_ppm(px, w, h), format="PPM")
            if self.scale != 1:
                photo = photo.zoom(self.scale)
            self.canvas.config(width=w * self.scale, height=h * self.scale)
            self.canvas.itemconfig(self.image_id, image=photo)
            self.photo = photo
        self.status.config(text=self.link.status)
        self.root.after(30, self.tick)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scale", type=int, default=2, help="window zoom factor (default 2)")
    args = ap.parse_args()
    root = tk.Tk()
    root.resizable(False, False)
    App(root, max(1, args.scale))
    root.mainloop()


if __name__ == "__main__":
    main()
