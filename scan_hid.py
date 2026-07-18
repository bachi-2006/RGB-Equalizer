"""
HID Device Scanner — run this to find the MSI keyboard controller.
Usage:  .venv\Scripts\python.exe scan_hid.py
"""

import pywinusb.hid as hid

# Known MSI / ITE / related VIDs
MSI_VENDOR_IDS = {
    0x1770: "ITE Technologies (common MSI KB)",
    0x048D: "ITE Technologies (alt)",
    0x04F2: "Chicony Electronics",
    0x0DB0: "Micro-Star International",
    0x1038: "SteelSeries",
    0x1462: "MSI (direct)",
    0x0457: "Silicon Integrated Systems",
}

print("=" * 72)
print(" ALL HID DEVICES")
print("=" * 72)

all_devices = hid.find_all_hid_devices()
for dev in sorted(all_devices, key=lambda d: (d.vendor_id, d.product_id)):
    vid  = dev.vendor_id
    pid  = dev.product_id
    prod = (dev.product_name  or "").strip()
    mfr  = (dev.vendor_name   or "").strip()
    flag = "  <-- POSSIBLE MSI KB" if vid in MSI_VENDOR_IDS else ""
    print(f"  VID={vid:04X} PID={pid:04X}  [{mfr}] {prod}{flag}")

print()
print("=" * 72)
print(" FILTERED — likely keyboard / backlight controllers")
print("=" * 72)

candidates = [
    d for d in all_devices
    if d.vendor_id in MSI_VENDOR_IDS
    or "mystic"     in (d.product_name or "").lower()
    or "backlight"  in (d.product_name or "").lower()
    or "keyboard"   in (d.product_name or "").lower()
    or "msi"        in (d.vendor_name  or "").lower()
    or "msi"        in (d.product_name or "").lower()
]

if not candidates:
    print("  (none matched — review full list above and share it)")
else:
    for dev in candidates:
        vid  = dev.vendor_id
        pid  = dev.product_id
        prod = (dev.product_name or "").strip()
        mfr  = (dev.vendor_name  or "").strip()
        why  = MSI_VENDOR_IDS.get(vid, "name match")
        # Collect report descriptors for usage pages
        try:
            dev.open()
            reports = dev.find_output_reports() + dev.find_feature_reports()
            pages = set()
            for r in reports:
                for k in r.keys():
                    pages.add(k >> 16)
            usage_info = ", ".join(f"UsagePage={p:#06x}" for p in sorted(pages)[:3]) or "no reports"
            dev.close()
        except Exception as e:
            usage_info = f"(could not open: {e})"

        print(f"  *** {why}")
        print(f"      VID={vid:04X} PID={pid:04X}")
        print(f"      Product : {prod}")
        print(f"      Mfr     : {mfr}")
        print(f"      Reports : {usage_info}")
        print()

print("Share the output above — it tells us which HID interface to target.")
