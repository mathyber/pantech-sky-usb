"""Command-line access to the phone's internal memory. Read-only.

usage (from the repository root):
  python -m apps.fs_cli ls [dir]            list a directory (default: the model's roots)
  python -m apps.fs_cli tree [dir]          list recursively with sizes
  python -m apps.fs_cli get FILE [OUT]      download one file
  python -m apps.fs_cli pull [DIR|all] [OUT]
                                            download a tree (default: everything into
                                            phone-fs/ at the repository root, git-ignored)
"""
import os
import sys
import time

from apps.common import REPO, human, local_path
from models import connect
from qcdiag.fs_legacy import FsError, LegacyFs


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] not in ("ls", "tree", "get", "pull"):
        print(__doc__)
        return 2
    cmd, args = argv[0], argv[1:]
    profile, diag = connect()
    warn = lambda d, e: print(f"  ! {d}: {e}", file=sys.stderr)  # noqa: E731
    with diag:
        fs = LegacyFs(diag, profile.fs_encoding)
        if cmd == "ls":
            if not args:
                print(f"{profile.model}, free: {human(fs.free_space())}")
                for r in profile.fs_roots:
                    print(f"{r}/")
                return 0
            dirs, files = fs.entries(args[0])
            for x in dirs:
                print(x + "/")
            for x, size in files:
                print(f"{x}  ({human(size)})")
        elif cmd == "tree":
            for top in (args[:1] or profile.fs_roots):
                for d, _dirs, files in fs.walk(top, warn):
                    print(f"{d}/")
                    for f, size in files:
                        print(f"  {f.rsplit('/', 1)[-1]}  ({human(size)})")
        elif cmd == "get":
            data = fs.read(args[0])
            out = args[1] if len(args) > 1 else local_path("", args[0].rsplit("/", 1)[-1],
                                                           profile.fs_encoding)
            with open(out, "wb") as f:
                f.write(data)
            print(f"{args[0]} -> {out} ({human(len(data))})")
        elif cmd == "pull":
            tops = profile.fs_roots if not args or args[0] == "all" else args[:1]
            out = args[1] if len(args) > 1 else os.path.join(REPO, "phone-fs")
            t0, nfiles, nbytes, failed = time.time(), 0, 0, []
            for top in tops:
                for _d, _dirs, files in fs.walk(top, warn):
                    for f, _size in files:
                        try:
                            data = fs.read(f)
                        except FsError as e:
                            failed.append(f)
                            warn(f, e)
                            continue
                        dst = local_path(out, f, profile.fs_encoding)
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        with open(dst, "wb") as fh:
                            fh.write(data)
                        nfiles += 1
                        nbytes += len(data)
                        print(f"{f}  ({human(len(data))})")
            print(f"\n{nfiles} files, {human(nbytes)} in {time.time() - t0:.0f} s"
                  f" -> {os.path.abspath(out)}; failed: {len(failed)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
