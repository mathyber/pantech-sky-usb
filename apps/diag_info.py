"""Read-only check of a connected phone: profile, firmware version, MTC and filesystem.

Sends only queries (VERNO, MTC screen info, FS free space). Useful when trying
a new model: it shows which layers answer.

usage: python -m apps.diag_info
"""
import sys

from apps.common import human
from models import connect
from pantech.mtc import Mtc, MtcNotSupported
from qcdiag.fs_legacy import FsError, LegacyFs
from qcdiag.version import verno


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    profile, diag = connect()
    with diag:
        dev = diag.dev
        print(f"profile : {profile.model} ({profile.name}), "
              f"USB {dev.idVendor:04x}:{dev.idProduct:04x}, DIAG interface {diag.interface}")
        v = verno(diag)
        tested = "tested" if v.ver_dir in profile.tested_firmware else "NOT tested with this profile"
        print(f"firmware: {v.ver_dir} ({tested}), built {v.comp_date} {v.comp_time}, "
              f"released {v.rel_date} {v.rel_time}, mob_model {v.mob_model}")
        try:
            m = Mtc(diag)
            print(f"MTC     : screen {m.width}×{m.height}, {m.bpp} bpp")
        except MtcNotSupported as e:
            print(f"MTC     : no ({e})")
        try:
            print(f"files   : free {human(LegacyFs(diag, profile.fs_encoding).free_space())}")
        except FsError as e:
            print(f"files   : no ({e})")


if __name__ == "__main__":
    main()
