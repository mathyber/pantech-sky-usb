"""Qualcomm DIAG command 0x00 (VERNO_F): firmware version and build dates."""
from dataclasses import dataclass


@dataclass
class Version:
    comp_date: str
    comp_time: str
    rel_date: str
    rel_time: str
    ver_dir: str
    scm: int
    mob_cai_rev: int
    mob_model: int
    mob_firm_rev: int
    raw: bytes


def verno(diag) -> Version:
    r = diag.request(b"\x00")
    if r[0] != 0x00 or len(r) < 52:
        raise RuntimeError(f"unexpected VERNO reply {r.hex(' ')}")
    p = r[1:]
    s = lambda a, n: p[a:a + n].decode("ascii", "replace")  # noqa: E731
    return Version(s(0, 11), s(11, 8), s(19, 11), s(30, 8), s(38, 8).rstrip("\0"),
                   p[46], p[47], p[48], p[49] | p[50] << 8, bytes(r))
