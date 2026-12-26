Labtainers arm64 appliance
==========================

An Ubuntu 24.04 arm64 virtual machine with the default Ubuntu (GNOME) desktop and Labtainers
installed from the upstream release (https://github.com/mfthomps/Labtainers), for Apple
Silicon Macs.  It is set up as the stock Labtainers x86 appliance is: user "student",
Labtainers in ~/labtainer, and a terminal that opens in the labtainer-student directory at
login.

  Login:     student / password123   (the stock appliance's credentials; logged in at boot)
  Defaults:  4 CPUs, 8 GB memory, 60 GB disk (thin), NAT networking, shared clipboard

Files
  labtainer-arm64.utm.zip   UTM bundle
  labtainer-arm64.ova       VirtualBox (7.1 or later, Apple Silicon) appliance
  labtainer-arm64.qcow2     the disk alone (QEMU)

UTM
  1. Unzip labtainer-arm64.utm.zip and double-click labtainer-arm64.utm (or File > Open in UTM).
  2. Start the VM.  The bundle sets: Virtualize (QEMU, aarch64), Emulated VLAN network (NAT),
     clipboard sharing on, display card virtio-gpu-pci (no GPU acceleration) with dynamic resolution.
     Keep a display card WITHOUT "GL" in its name: the GNOME desktop draws in software.

VirtualBox
  1. File > Import Appliance, choose labtainer-arm64.ova, import.
  2. Start the VM.  The appliance sets: NAT, bidirectional shared clipboard, VMSVGA display,
     EFI, VirtIO SCSI disk.  The Guest Additions are installed in the VM.

What to expect
  The framework is the upstream release, which is built for x86: upstream publishes its lab
  images for amd64 only and its capinout program is an amd64 executable.  Until arm64 support
  is part of an upstream release, labs are not expected to run in this VM.  The VM itself is
  ready for them: Docker, the cgroup v1 kernel parameter that Ubuntu 16.04 and CentOS 7 lab
  containers need (systemd.unified_cgroup_hierarchy=0), and the framework's python environment.

  As on the stock appliance, update-labtainer.sh runs once at the first login.

  An OpenSSH server is installed and running, as install-docker-ubuntu.sh sets up on a stock
  install.  Change the password of "student" before attaching the VM to a network that others
  can reach.

Trying the arm64 port
  The arm64 port is the branch feat/arm64-native of https://github.com/spencer-dollahite/Labtainers.
  To replace the upstream tree with a checkout of it (the upstream tree is kept beside it):

      rm -f ~/labtainer/.doupdate
      mv ~/labtainer/trunk ~/labtainer/trunk.upstream
      git clone --depth 1 --branch feat/arm64-native https://github.com/spencer-dollahite/Labtainers.git ~/labtainer/trunk
      cd ~/labtainer/trunk
      mkdir -p logs
      sed -i -E 's|^([[:space:]]*)#?ARM64_REGISTRY.*|\1ARM64_REGISTRY ssdollahite|' config/labtainer.config
      (cd tool-src/capinout && sh ./mkit.sh)
      ln -sf ~/labtainer/trunk/setup_scripts/update-labtainer.sh scripts/labtainer-student/bin/update-labtainer.sh
      cd ~/labtainer/labtainer-student

  Then "labtainer telnetlab".  Later updates:  git -C ~/labtainer/trunk pull
  Do not run update-labtainer.sh after the switch: it unpacks the upstream release over the
  checkout.  docs/arm64/LAB-STATUS.md in the checkout lists the labs.

Differences from the stock x86 appliance
  - arm64, Ubuntu 24.04.
  - The desktop session runs on X11 (WaylandEnable=false, as vm-profile-add.sh sets).
  - Firefox is Mozilla's package instead of the Ubuntu snap.
  - Docker's packages come from Docker's repository for arm64.
