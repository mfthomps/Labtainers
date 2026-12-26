#!/usr/bin/env python3
"""Package the appliance as a UTM bundle for Apple Silicon (QEMU backend, virtualized).
Settings: Emulated VLAN networking (NAT), clipboard sharing (SPICE agent in the guest),
virtio-gpu-pci display without GPU acceleration (the GNOME desktop renders in software; the
GL-accelerated display cards showed a black screen with GNOME), dynamic resolution, VirtIO disk.
Keys and values follow UTM's Configuration/*.swift (ConfigurationVersion 4).  UTM creates
Data/efi_vars.fd itself on first start."""
import os, plistlib, random, shutil, sys, uuid, zipfile, hashlib
OUT = os.environ["OUT"]
NAME = os.environ.get("NAME", "labtainer-arm64")
CPUS = int(os.environ.get("CPUS", "4")); MEM_MB = int(os.environ.get("MEM_MB", "8192"))
SRC = os.path.join(OUT, f"{NAME}.qcow2")
BUNDLE = os.path.join(OUT, f"{NAME}.utm")
mac = "52:54:00:" + ":".join(f"{random.randrange(256):02x}" for _ in range(3))
cfg = {
    "Backend": "QEMU",
    "ConfigurationVersion": 4,
    "Information": {"Name": "Labtainers ARM", "IconCustom": False, "Icon": "ubuntu",
                    "Notes": "Labtainers arm64 appliance. Login student / password123. "
                             "In the terminal: labtainer <labname>",
                    "UUID": str(uuid.uuid4()).upper()},
    "System": {"Architecture": "aarch64", "Target": "virt", "CPU": "default",
               "CPUFlagsAdd": [], "CPUFlagsRemove": [], "CPUCount": CPUS,
               "ForceMulticore": False, "MemorySize": MEM_MB, "JITCacheSize": 0},
    "QEMU": {"DebugLog": False, "UEFIBoot": True, "RNGDevice": True, "BalloonDevice": False,
             "TPMDevice": False, "Hypervisor": True, "TSO": False, "RTCLocalTime": False,
             "PS2Controller": False, "AdditionalArguments": []},
    "Input": {"UsbBusSupport": "3.0", "UsbSharing": False, "MaximumUsbShare": 3},
    "Sharing": {"DirectoryShareMode": "None", "DirectoryShareReadOnly": False, "ClipboardSharing": True},
    "Display": [{"Hardware": "virtio-gpu-pci", "DynamicResolution": True,
                 "UpscalingFilter": "Linear", "DownscalingFilter": "Linear", "NativeResolution": False}],
    "Drive": [{"Identifier": str(uuid.uuid4()).upper(), "ImageName": f"{NAME}.qcow2",
               "ImageType": "Disk", "Interface": "VirtIO", "ReadOnly": False}],
    "Network": [{"Mode": "Emulated", "Hardware": "virtio-net-pci", "MacAddress": mac,
                 "IsolateFromHost": False, "PortForward": []}],
    "Serial": [],
    "Sound": [],
}
shutil.rmtree(BUNDLE, ignore_errors=True)
os.makedirs(os.path.join(BUNDLE, "Data"))
with open(os.path.join(BUNDLE, "config.plist"), "wb") as f:
    plistlib.dump(cfg, f, fmt=plistlib.FMT_XML)
shutil.copyfile(SRC, os.path.join(BUNDLE, "Data", f"{NAME}.qcow2"))
plistlib.load(open(os.path.join(BUNDLE, "config.plist"), "rb"))  # re-parse check
zpath = os.path.join(OUT, f"{NAME}.utm.zip")
with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as z:
    for root, _, files in os.walk(BUNDLE):
        for fn in files:
            p = os.path.join(root, fn)
            z.write(p, os.path.relpath(p, OUT))
h = hashlib.sha256()
with open(zpath, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
open(zpath + ".sha256", "w").write(f"{h.hexdigest()}  {os.path.basename(zpath)}\n")
shutil.rmtree(BUNDLE)
print(open(zpath + ".sha256").read().strip()); print(os.path.getsize(zpath), "bytes")
print("=== UTM bundle done")
