# pantech-sky-usb

**English** | [Русский](README.ru.md)

Control a Pantech SKY phone from a PC over USB:
- see the phone's screen in a window on the PC;
- use the mouse instead of the touchscreen;
- browse and download files from the phone's **internal** memory.

Everything goes through Qualcomm's DIAG service interface. Nothing needs to be installed on the phone.

> **Tested only on the SKY Pandora IM-U590S** (firmware S0189123), on Windows 11.
> The code is split into layers, so other Qualcomm-based SKY models could be added
> as separate profiles. Whether it works on them is unknown.

How all of this was found (firmware analysis, protocols, the driver saga):
[sky-pandora-IM-U590S](https://github.com/mathyber/sky-pandora-IM-U590S) (in Russian).

## What it does

| Program | How to start | What it does |
|---|---|---|
| Remote touch | `run_remote_touch.bat [zoom]` | Shows the phone screen in a window at about 3 frames/s. Click = tap; hold or drag = swipe or long press |
| Phone files | `run_phone_files.bat` | Folder tree, picture preview, download a file or a whole folder |
| Files CLI | `python -m apps.fs_cli ls / tree / get / pull` | The same from the console; `pull` saves everything to `phone-fs/` by default (git-ignored) |
| Check | `python -m apps.diag_info` | Shows the model and firmware, and whether the screen and file system answer |

<p align="center">
  <img src="img/1.png" alt="Remote touch: the phone screen in a PC window" height="320">
  &nbsp;
  <img src="img/2.png" alt="Phone files: folder tree, file list and picture preview" height="320">
</p>
<p align="center"><i>Left: remote touch. Right: the phone file browser.</i></p>

The tools are **read-only**: they never create, delete or change files on the phone.
The touch window and the files window use the same USB interface, so only one of them can be open at a time.

## Setup

1. **Cable.** One that worked is sold as a cable for Samsung cameras:
   **Samsung SUC-C3** (also sold as CB20U05A / CB20U12). The phone should show up as USB device `10A9:1103`.
2. **Driver** (Windows 10/11 x64). Run `drivers\im-u590s\install.bat` and accept the administrator prompt.
   - It installs two INF files that bind Windows' **built-in** drivers: `usbccgp` for the whole device and `WinUSB` for the DIAG interface MI_03.
   - The package contains no driver code of its own.
   - Windows 11 won't load Pantech's original driver (`PSKTBUS.sys`) when memory integrity (HVCI) is on. It fails with code 39.
   - The catalog is signed with a self-signed certificate. Its private key is deleted right away, so the certificate can't sign anything else.
   - After installation Windows picks the phone up by itself, on any USB port and after replugging.
   - To remove the driver and the certificate, run `install.bat -Uninstall`.
3. **Python 3.10+.** On first run the bat files create `.venv` and install the dependencies
   from `requirements.txt` (pyusb, libusb-package, numpy, pillow).
   To run the modules by hand, run `python -m venv .venv`, then `.venv\Scripts\pip install -r requirements.txt`.

## Layers

```
apps/      windows and CLI: remote_touch, phone_files, fs_cli, diag_info
models/    per-model profiles: VID/PID, DIAG interface number, filename encoding, FS roots
pantech/   Pantech commands: MTC (0xF0), screen and touch
qcdiag/    generic Qualcomm DIAG: HDLC/CRC, USB transport, VERNO, legacy FS (0x59)
```

Lower layers know nothing about the upper ones.
- `qcdiag` should suit any Qualcomm phone of that era with DIAG open.
- `pantech` holds commands found in the IM-U590S firmware. Other SKY models probably have similar ones, but this is not verified.

### Protocols

**MTC (DIAG 0xF0)** is Pantech's service command:

| Request | Reply / effect |
|---|---|
| `F0 00 00` | screen size and bits per pixel: 240×400, 16 |
| `F0 01 00 x y w h` | 0x14-byte header plus RGB565 pixels. A full frame takes ~0.36 s |
| `F0 04 00 type x y` | touch: 2 = tap, 4 = pen down, 5 = release |

**Legacy FS (DIAG 0x59)** is Qualcomm's old file protocol (before EFS2). It answers without unlocking.
- Directory listing uses ops 0x0A/0x0B: open, then iterate one entry at a time. Status 0x1C marks the end.
- File reading uses op 4: blocks of up to 256 bytes, with a block counter that runs 1..255 and wraps.
- Op 0x0C reports free space.
- Filenames are cp949 (Korean EUC-KR).
- Speed is about 95 KB/s.
- User data is under `skp/u/` (`UDATA:/` in the firmware). Photos are in `skp/u/fine/oem/camera/saved`.

Only these requests are used. Unknown DIAG commands are never sent to the phone: some of them
erase memory or change settings.

## Adding another model

1. Find the VID:PID and which interface answers DIAG (usually the FF/FF/FF class interface).
2. Copy `models/im_u590s.py` to a new file, adjust the fields, and add the profile to `PROFILES` in `models/__init__.py`.
3. Bind WinUSB to the DIAG interface: copy `drivers/im-u590s` and change VID/PID/MI in the INFs.
4. Run `python -m apps.diag_info`. It sends only safe queries and shows which layers answer.
