"""Helpers shared by the apps."""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def local_path(out, phone_path, encoding="cp949"):
    """Safe local path for a phone path: no '..', Windows-legal names, readable Korean."""
    parts = [p for p in phone_path.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    bad = str.maketrans('<>:"|?*', "_______")
    parts = [p.encode(encoding, "surrogateescape").decode(encoding, "replace").translate(bad)
             for p in parts]
    return os.path.join(out, *parts)


def human(n):
    for unit in ("Б", "КБ", "МБ"):
        if n < 1024 or unit == "МБ":
            return f"{n:.0f} {unit}" if unit == "Б" else f"{n:.1f} {unit}"
        n /= 1024
