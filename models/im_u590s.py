"""Pantech SKY Pandora IM-U590S (SK Telecom, Qualcomm MSM6290, 2009-2010).

USB in normal mode: 10A9:1103, six interfaces; DIAG is the vendor-class
interface MI_03 (FF/FF/FF, bulk 0x83/0x02). Verified 2026-12 on firmware S0189123.
Filesystem roots were found by probing names harvested from firmware S0189128;
other roots may exist.
"""
from . import Profile

PROFILE = Profile(
    name="SKY Pandora",
    model="IM-U590S",
    vid=0x10A9,
    pids=(0x1103,),
    diag_interface=3,
    fs_encoding="cp949",
    fs_roots=("skp", "brew", "mmgsdi", "etc", "pdb", "protocol", "pdp_profiles", "qtdmb", "sms"),
    fs_aliases={"UDATA:/": "skp/u/"},
    tested_firmware=("S0189123",),
    features=("screen", "touch", "files"),
)
