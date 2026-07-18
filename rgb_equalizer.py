"""
RGB Keyboard Equalizer -- MSI MysticLight MS-1565 (PID 0x1601)
===============================================================
Captures system audio via WASAPI loopback, runs real-time FFT, and maps
bass/mid-low/mid-high/treble to the 4 keyboard zones on MSI laptops.

Protocol reverse-engineered from OpenRGB source:
  Controllers/MSIKeyboardController/MSIMysticLightKBController/

Usage
-----
    .venv\Scripts\python.exe rgb_equalizer.py           # run equalizer
    .venv\Scripts\python.exe rgb_equalizer.py --probe   # flash test
    .venv\Scripts\python.exe rgb_equalizer.py --list    # list HID devices
"""

import sys
import time
import threading
import ctypes
import ctypes.wintypes as wintypes
from collections import deque

import numpy as np

try:
    import pyaudiowpatch as pyaudio
except ImportError:
    print("[!] pyaudiowpatch not installed.  Run:  pip install pyaudiowpatch")
    sys.exit(1)

import pywinusb.hid as hid_lib


# ================================================================
#  CONFIGURATION
# ================================================================

MSI_VID    = 0x1462
MSI_PID    = 0x1601

TARGET_FPS = 30
N_FFT      = 2048
CHUNK_SIZE = 512
GAIN       = 5.0     # raise if colours look dim
SMOOTHING  = 0.55    # 0 = instant snap, 0.9 = very smooth

MIN_FREQ   = 40
MAX_FREQ   = 16_000

# 4 hardware zones: bass(left) -> treble(right)
# Each entry: (R, G, B)
ZONE_COLORS = [
    (255,  20,   0),   # zone 1 = bass       -> red
    (255, 160,   0),   # zone 2 = low-mid    -> orange
    ( 20, 220,  20),   # zone 3 = high-mid   -> green
    (  0, 100, 255),   # zone 4 = treble     -> blue
]

# Zone bitmask map  (from OpenRGB zone_map)
#   zone 1=1, zone 2=2, zone 3=4, zone 4=8, all=15
ZONE_BITMASK = [1, 2, 4, 8]

N_ZONES = len(ZONE_COLORS)


# ================================================================
#  WINDOWS HID -- HidD_SetFeature via hid.dll
# ================================================================

kernel32 = ctypes.windll.kernel32
hid_dll  = ctypes.windll.hid

GENERIC_RW    = 0xC0000000
FILE_SHARE_RW = 0x00000003
OPEN_EXISTING = 3
IVHV          = ctypes.c_void_p(-1).value


def _open_device(path: str):
    h = kernel32.CreateFileW(
        path, GENERIC_RW, FILE_SHARE_RW,
        None, OPEN_EXISTING, 0, None
    )
    return None if h == IVHV else h


def _set_feature(handle, data: bytes) -> bool:
    """Windows equivalent of hid_send_feature_report."""
    buf = (ctypes.c_byte * len(data))(*data)
    return bool(hid_dll.HidD_SetFeature(handle, buf, len(data)))


def _close_device(handle):
    kernel32.CloseHandle(handle)


# ================================================================
#  MSI MS-1565 PROTOCOL  (64-byte feature reports, report_id=0x02)
#
#  Step 1 -- zone select:
#    [0x02, 0x01, zone_bitmask, 0, 0, ...]   (64 bytes)
#
#  Step 2 -- color data:
#    [0x02, 0x02, mode, speed2, speed1, 0x00, 0x00, 0x0F, 0x01, wave_dir,
#     kf0.time(0), kf0.R, kf0.G, kf0.B,
#     kf1.time(100), 0, 0, 0,               <- end-of-keyframe marker
#     ... padding zeros to 64 bytes]
#
#  mode: 0=off, 1=steady, 2=breathing, 3=cycle, 4=wave
# ================================================================

REPORT_LEN = 64
REPORT_ID  = 0x02

def _pad64(lst: list) -> bytes:
    return bytes(lst + [0] * (REPORT_LEN - len(lst)))

def set_zone_static(handle, zone_index: int, r: int, g: int, b: int) -> bool:
    """Set one zone to a static colour using the MS-1565 feature-report protocol."""
    bitmask = ZONE_BITMASK[zone_index]

    # Packet 1: select zone
    pkt_zone = _pad64([REPORT_ID, 0x01, bitmask])
    if not _set_feature(handle, pkt_zone):
        return False

    # Packet 2: steady colour with one keyframe
    #   color_keyframes[0]: time_frame=0, R, G, B
    #   color_keyframes[1]: time_frame=100 (end marker)
    pkt_color = _pad64([
        REPORT_ID,
        0x02,         # packet_id
        0x01,         # mode = steady
        0x00,         # speed2
        0x00,         # speed1
        0x00,         # unused
        0x00,         # unused2
        0x0F,         # unused3 (constant from firmware)
        0x01,         # unused4 (constant from firmware)
        0x00,         # wave_dir
        0x00, r, g, b,          # keyframe[0]: time=0, RGB
        0x64, 0x00, 0x00, 0x00, # keyframe[1]: time=100 (end), RGB=0
    ])
    return _set_feature(handle, pkt_color)


def set_all_zones(handle, colors: list) -> bool:
    """Push colours to all N_ZONES zones."""
    ok = True
    for i, (r, g, b) in enumerate(colors):
        if not set_zone_static(handle, i, r, g, b):
            ok = False
    return ok


# ================================================================
#  FIND MSI DEVICE PATH
# ================================================================

def find_msi_paths():
    filt = hid_lib.HidDeviceFilter(vendor_id=MSI_VID, product_id=MSI_PID)
    return [d.device_path for d in filt.get_devices()
            if hasattr(d, "device_path")]


# ================================================================
#  AUDIO
# ================================================================

_audio_lock = threading.Lock()
_audio_buf  = deque(maxlen=N_FFT)
_running    = True


def audio_callback(in_data, frame_count, time_info, status):
    try:
        samples = np.frombuffer(in_data, dtype=np.float32)
        mono    = (samples[0::2] * 0.5 + samples[1::2] * 0.5
                   if samples.size % 2 == 0 else samples)
        with _audio_lock:
            _audio_buf.extend(mono.tolist())
    except Exception:
        pass
    return (None, pyaudio.paContinue)


def get_loopback_device(p):
    try:
        info    = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        out_idx = info.get("defaultOutputDevice", -1)
        default = p.get_device_info_by_index(out_idx)
    except Exception:
        return None, 2, 44100

    loopback = None
    try:
        for dev in p.get_loopback_device_info_generator():
            if default["name"] in dev["name"]:
                loopback = dev
                break
    except Exception:
        pass

    if loopback is None:
        print("[~] No WASAPI loopback found; using default mic.")
        return None, 2, 44100

    print(f"[+] Loopback: [{loopback['index']}] {loopback['name']}")
    return int(loopback["index"]), int(loopback["maxInputChannels"]), int(loopback["defaultSampleRate"])


def compute_bands(buf, n_bands: int, sample_rate: int):
    if len(buf) < N_FFT:
        return [0.0] * n_bands
    data     = np.array(buf, dtype=np.float32)
    spectrum = np.abs(np.fft.rfft(data * np.hanning(len(data)), n=N_FFT))
    freqs    = np.fft.rfftfreq(N_FFT, d=1.0 / sample_rate)
    edges    = np.logspace(np.log10(MIN_FREQ), np.log10(MAX_FREQ), n_bands + 1)
    bands    = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (freqs >= lo) & (freqs < hi)
        bands.append(float(np.mean(spectrum[m])) if m.any() else 0.0)
    return bands


# ================================================================
#  CLI HELPERS
# ================================================================

def cmd_list():
    print("All HID devices:\n")
    for d in sorted(hid_lib.find_all_hid_devices(),
                    key=lambda x: (x.vendor_id, x.product_id)):
        tag = " <-- MSI KB" if d.vendor_id == MSI_VID and d.product_id == MSI_PID else ""
        print(f"  {d.vendor_id:04X}:{d.product_id:04X}  "
              f"{(d.vendor_name or '').strip()} | "
              f"{(d.product_name or '').strip()}{tag}")


def cmd_probe():
    """Flash each zone red then green to confirm protocol works."""
    paths = find_msi_paths()
    if not paths:
        print(f"[!] No MSI device found. Run --list."); return

    h = _open_device(paths[0])
    if h is None:
        print("[!] Cannot open device -- try Administrator."); return

    print(f"[+] Opened: {paths[0]}")
    print("[*] Flashing zones red -> green -> off ...")

    # All red
    set_all_zones(h, [(180, 0, 0)] * N_ZONES)
    time.sleep(1.0)
    # All green
    set_all_zones(h, [(0, 180, 0)] * N_ZONES)
    time.sleep(1.0)
    # All blue
    set_all_zones(h, [(0, 0, 180)] * N_ZONES)
    time.sleep(1.0)
    # Zone-by-zone
    for i in range(N_ZONES):
        colors = [(0, 0, 0)] * N_ZONES
        colors[i] = (180, 180, 0)
        set_all_zones(h, colors)
        time.sleep(0.6)
    # Off
    set_all_zones(h, [(0, 0, 0)] * N_ZONES)
    _close_device(h)
    print("[*] Done. Did the keyboard light up? If not, run as Administrator.")


# ================================================================
#  MAIN EQUALIZER
# ================================================================

def run():
    global _running

    paths = find_msi_paths()
    if not paths:
        print(f"[!] MSI keyboard (VID={MSI_VID:04X} PID={MSI_PID:04X}) not found.")
        sys.exit(1)

    handle = None
    for p in paths:
        h = _open_device(p)
        if h is not None:
            handle = h
            print(f"[+] Opened: {p}")
            break

    if handle is None:
        print("[!] Could not open device. Try running as Administrator.")
        sys.exit(1)

    # Brief white flash to confirm connection
    set_all_zones(handle, [(60, 60, 60)] * N_ZONES)
    time.sleep(0.3)
    set_all_zones(handle, [(0, 0, 0)] * N_ZONES)

    pa  = pyaudio.PyAudio()
    dev_idx, channels, sample_rate = get_loopback_device(pa)

    stream = pa.open(
        format             = pyaudio.paFloat32,
        channels           = channels,
        rate               = sample_rate,
        frames_per_buffer  = CHUNK_SIZE,
        input              = True,
        input_device_index = dev_idx,
        stream_callback    = audio_callback,
    )

    print(f"\n[*] Equalizer running ({N_ZONES} zones) -- press Ctrl-C to stop.\n")
    stream.start_stream()

    smooth   = [0.0] * N_ZONES
    peaks    = [0.05] * N_ZONES
    interval = 1.0 / TARGET_FPS

    try:
        while _running and stream.is_active():
            t0 = time.perf_counter()

            with _audio_lock:
                buf = list(_audio_buf)

            raw_bands = compute_bands(buf, N_ZONES, sample_rate)
            colors = []
            for i in range(N_ZONES):
                # Update rolling peak for this specific band
                peaks[i] = max(peaks[i] * 0.98, raw_bands[i], 1e-4)
                
                # Normalize raw band relative to its own rolling peak
                val = raw_bands[i] / peaks[i]
                
                # Apply smoothing
                smooth[i] = smooth[i] * SMOOTHING + val * (1.0 - SMOOTHING)
                lvl = min(smooth[i] * GAIN, 1.0)
                
                r, g, b = ZONE_COLORS[i]
                colors.append((int(r * lvl), int(g * lvl), int(b * lvl)))

            set_all_zones(handle, colors)

            time.sleep(max(0.0, interval - (time.perf_counter() - t0)))

    except KeyboardInterrupt:
        print("\n[*] Stopping...")
    finally:
        set_all_zones(handle, [(0, 0, 0)] * N_ZONES)
        _close_device(handle)
        stream.stop_stream()
        stream.close()
        pa.terminate()
        print("[*] Done.")


if __name__ == "__main__":
    if "--list"  in sys.argv: cmd_list()
    elif "--probe" in sys.argv: cmd_probe()
    else: run()
