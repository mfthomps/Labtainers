# Labtainers arm64 appliance

Scripts that build an arm64 Ubuntu 24.04 desktop VM mirroring the stock Labtainers appliance
(default GNOME desktop, user `student`, Labtainers under `~/labtainer`, the labtainer-student
terminal at login), packaged for Apple Silicon as a UTM bundle and a VirtualBox OVA, each with a
`.sha256`.

What is installed as `~/labtainer` is chosen with `LABTAINER_SOURCE`:

* `upstream` (default): upstream's release tar (`LABTAINER_TAR_URL`, default the latest release
  of mfthomps/Labtainers), unpacked in the home directory as on the stock appliance, with the
  first-login update scheduled.  No file of this branch is in the VM, no image is staged, and
  labs are not expected to run until arm64 support is in a release.  `README-appliance.txt`
  (copied into the VM) gives the commands that replace the tree with a checkout of the branch.
* `branch`: a shallow git checkout of the branch the build runs from, with `ARM64_REGISTRY`
  set and capinout built for arm64 (see `docs/arm64/README.md`).

## Build

    sudo apt-get install qemu-utils cloud-guest-utils zerofree uuid-runtime libarchive-tools curl git
    # on an x86_64 host also: qemu-user-static (the chroot then runs emulated; allow several hours)
    arm64-appliance/seed-images.sh ~/labtainer-arm64-appliance/seed telnetlab wireshark-intro pubkey   # optional
    arm64-appliance/build.sh all

Artifacts land in `$OUT` (default `~/labtainer-arm64-appliance/out`):
`labtainer-arm64.utm.zip`, `labtainer-arm64.ova`, their `.sha256`, `README.txt`, and the
intermediate `labtainer-arm64.qcow2`.

| Script | Purpose |
| --- | --- |
| `build.sh` | stages: `payload` (distribution layout from git, Guest Additions, cloud image), `provision` (chroot install), `finalize` (seed images, EFI fallback, compress), `check`, `package` |
| `provision-inner.sh` | runs in the chroot: GNOME desktop, Docker, the framework's python venv, user, Labtainers layout, kernel parameter, first-boot image loader |
| `fetch-guest-additions.sh`, `vbox-guest-additions.sh` | VirtualBox Guest Additions (checksum-verified ISO; modules built for the appliance kernel) |
| `build-utm.py`, `build-ova.sh` | packaging |
| `seed-images.sh` | `docker save` of locally built arm64 lab, base and grader images for first-boot loading |
| `check-appliance.sh` | static checks of the built disk |
| `upstream-test.sh` | run in the VM by `boot-test.sh`: the checks for an upstream install (tree and revision, cgroup v1, Docker, `labtainer` on the PATH) |
| `boot-test.sh`, `lab-test.sh` | boot the result under QEMU; require the GNOME desktop and the cgroup v1 hierarchy; `lab-test.sh` then starts telnetlab, wireshark-intro and pubkey in the VM and requires a running systemd in their containers |

## VM settings

| | UTM bundle | VirtualBox OVA |
| --- | --- | --- |
| Network | Emulated VLAN (NAT), virtio-net | NAT |
| Clipboard | sharing on; `spice-vdagent` in the guest | bidirectional; Guest Additions in the guest |
| Display | `virtio-gpu-pci` (no GPU acceleration), dynamic resolution | VMSVGA, 128 MB |
| Disk | VirtIO, qcow2 | VirtIO SCSI, stream-optimized VMDK |
| Firmware | UEFI | EFI |
| CPU / memory / disk | 4 / 8 GB / 60 GB (`CPUS`, `MEM_MB`, `DISK_GB`) | same |

## How it mirrors the stock appliance, and where it differs

The points marked (branch) apply to `LABTAINER_SOURCE=branch` only.


Same: Ubuntu desktop with GNOME and gdm3; user `student` / `password123` in the `sudo` and
`docker` groups; Docker CE from Docker's apt repository; `/opt/labtainer/venv`; the `.bashrc`
lines, links and login terminal that `install-labtainer.sh`, `install-docker-ubuntu.sh` and
`vm-profile-add.sh` create; `systemd.unified_cgroup_hierarchy=0` on the kernel command line.

Different, each because the build or arm64 requires it:

* (branch) `~/labtainer/trunk` is a shallow git checkout of the branch the build runs from
  (`APPLIANCE_GIT_URL`, `APPLIANCE_GIT_BRANCH`; default: this checkout's `origin` and branch),
  not the distribution tar, so the VM follows the branch with `git -C ~/labtainer/trunk pull`.
  The branch must be pushed before the build.  The paths the framework uses are the same.
* The install steps are replayed in a chroot instead of running `install-labtainer.sh`, which
  starts Docker, pulls images and reboots.
* The session is X11 (`WaylandEnable=false`), with automatic login.  The SPICE and VirtualBox
  clipboard agents work on Xorg.
* Firefox is Mozilla's apt package; the Ubuntu package installs a snap, which a chroot cannot do.
* (branch) No update is scheduled at first login and `update-labtainer.sh` must not be run: it installs
  the amd64 release over the arm64-capable tree.
* (branch) `ARM64_REGISTRY` is set (default `ssdollahite`, the namespace chosen for the arm64 images;
  none is published there yet).  Images staged with `seed-images.sh` are loaded from
  `/var/lib/labtainer-seed` at first boot; they must carry that registry name
  (`docker tag <image> <registry>/<name>`).
* `dns-add.py` and `pull-all.sh` are not run.

SSH: `openssh-server` is installed and enabled, because `install-docker-ubuntu.sh` installs it
on a stock install; nothing else about it is configured.

## Building on a shared or emulated host

* `RESUME=1 arm64-appliance/build.sh provision` carries on with the existing disk after a failed
  provision: the system part (packages, user, desktop, kernel parameter) is skipped once it has
  completed, and the Labtainers part is redone from the start.
* On an x86_64 host the chroot depends on the `qemu-aarch64` entry in `binfmt_misc`.  A
  privileged container that runs systemd (a Labtainers lab, for one) replaces the host's
  `binfmt_misc` entries when it starts, and the chroot then fails with `Exec format error`.
  `sudo systemctl restart systemd-binfmt` restores the entry; resume the build afterwards.
* Under emulation the apt hooks that rebuild the command-not-found index, the update-notifier
  message and the AppStream cache take up to an hour per `apt-get update`; the build sets them
  aside and puts them back at the end.
