"""Layer 3: per-model profiles. Adding a phone = adding a module here (+ a driver INF).

Only models that were actually tested are listed; nothing is assumed for others.
"""
from dataclasses import dataclass, field

from qcdiag.transport import Diag, find_devices


@dataclass(frozen=True)
class Profile:
    name: str                    # marketing name
    model: str                   # model code
    vid: int
    pids: tuple                  # USB product IDs in normal mode
    diag_interface: int          # USB interface number carrying DIAG
    fs_encoding: str = "cp949"   # filename encoding on the phone
    fs_roots: tuple = ()         # top-level dirs (the root itself cannot be listed)
    fs_aliases: dict = field(default_factory=dict)  # firmware path prefixes -> real dirs
    tested_firmware: tuple = ()  # VERNO ver_dir strings verified with this profile
    features: tuple = ()         # verified: "screen", "touch", "files"


from . import im_u590s  # noqa: E402

PROFILES = [im_u590s.PROFILE]


class NoPhone(RuntimeError):
    pass


def connect():
    """Find a known phone and open its DIAG channel. Returns (profile, Diag)."""
    unknown = []
    for p in PROFILES:
        devs = find_devices(p.vid, p.pids)
        if devs:
            return p, Diag(devs[0], p.diag_interface)
    for vid in {p.vid for p in PROFILES}:
        unknown += [f"{d.idVendor:04x}:{d.idProduct:04x}" for d in find_devices(vid, range(0x10000))]
    if unknown:
        raise NoPhone(f"connected device {', '.join(unknown)} has no profile yet "
                      "(see README: adding a model)")
    raise NoPhone("phone not found: check the cable and the driver (drivers/)")
