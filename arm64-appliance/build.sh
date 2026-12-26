#!/bin/bash
#
# Build the Labtainers arm64 appliance: an Ubuntu 24.04 arm64 desktop VM (default GNOME) with
# Labtainers installed as on the stock x86 appliance, packaged as a UTM bundle and a VirtualBox OVA.
#
#   ./build.sh all            payload, provision, finalize, check, package
#   ./build.sh <stage>        one of: payload provision finalize check package
#   RESUME=1 ./build.sh provision   carry on with the existing disk after a failed provision
#
# Runs on an arm64 Linux host, or on an x86_64 host with qemu-user-static registered in
# binfmt_misc (the chroot then runs under emulation and the provision stage takes hours).
# Needs: sudo, qemu-utils (qemu-img, qemu-nbd), cloud-guest-utils (growpart), e2fsprogs,
# zerofree, curl, git, python3, uuid-runtime, and bsdtar or isoinfo.
#
#   WORK      build directory                         (default ~/labtainer-arm64-appliance)
#   OUT       where the artifacts are written         (default $WORK/out)
#   NAME      artifact base name                      (default labtainer-arm64)
#   DISK_GB / MEM_MB / CPUS   VM defaults             (default 60 / 8192 / 4)
#   SEED_DIR  directory of "docker save" tar files of arm64 images, loaded into Docker at
#             first boot (default $WORK/seed; may be empty or absent).  See seed-images.sh
#   ARM64_REGISTRY  value of ARM64_REGISTRY in the appliance's labtainer.config
#             (default ssdollahite; see docs/arm64/README.md)
#   NBD       nbd device used to mount the disk       (default /dev/nbd2)
#
set -euo pipefail
# Mounts are made in a private mount namespace: host services with their own namespace would
# otherwise keep the disk's filesystems mounted after this script unmounts them, and writes
# can then be lost when the nbd device is disconnected.
if [ "${LABTAINER_APPLIANCE_NS:-}" != 1 ]; then
  exec sudo unshare -m --propagation private sudo -u "$(id -un)" env LABTAINER_APPLIANCE_NS=1 HOME="$HOME" PATH="$PATH" \
    WORK="${WORK:-}" OUT="${OUT:-}" NAME="${NAME:-}" NBD="${NBD:-}" SEED_DIR="${SEED_DIR:-}" DISK_GB="${DISK_GB:-}" MEM_MB="${MEM_MB:-}" CPUS="${CPUS:-}" \
    RESUME="${RESUME:-}" ARM64_REGISTRY="${ARM64_REGISTRY:-}" IMG_URL="${IMG_URL:-}" LABTAINER_SOURCE="${LABTAINER_SOURCE:-}" LABTAINER_TAR_URL="${LABTAINER_TAR_URL:-}" \
    APPLIANCE_GIT_URL="${APPLIANCE_GIT_URL:-}" APPLIANCE_GIT_BRANCH="${APPLIANCE_GIT_BRANCH:-}" bash "$0" "$@"
fi
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
STAGE="${1:-all}"
WORK="${WORK:-$HOME/labtainer-arm64-appliance}"; OUT="${OUT:-$WORK/out}"
NAME="${NAME:-labtainer-arm64}"
DISK_GB="${DISK_GB:-60}"; MEM_MB="${MEM_MB:-8192}"; CPUS="${CPUS:-4}"
SEED_DIR="${SEED_DIR:-$WORK/seed}"
# what is installed as ~/labtainer: "upstream" (the release tar, as the stock appliance) or
# "branch" (a git checkout of this repository's branch, with arm64 support)
LABTAINER_SOURCE="${LABTAINER_SOURCE:-upstream}"
LABTAINER_TAR_URL="${LABTAINER_TAR_URL:-https://github.com/mfthomps/Labtainers/releases/latest/download/labtainer.tar}"
ARM64_REGISTRY="${ARM64_REGISTRY:-ssdollahite}"
NBD="${NBD:-/dev/nbd2}"
IMG_URL="${IMG_URL:-https://cloud-images.ubuntu.com/noble/current/noble-server-cloudimg-arm64.img}"
PAY="$WORK/payload"; VM="$WORK/vm"; MNT="$VM/mnt"; DISK="$VM/$NAME.qcow2"
export OUT NAME DISK_GB MEM_MB CPUS
log(){ echo "=== $(date -u +%FT%TZ) $*"; }
mkdir -p "$WORK" "$OUT" "$PAY" "$VM"

case "$(uname -m)" in
  aarch64) ;;
  *) [ -e /proc/sys/fs/binfmt_misc/qemu-aarch64 ] || { echo "not an arm64 host and qemu-aarch64 is not registered in binfmt_misc (install qemu-user-static)"; exit 1; } ;;
esac

attach(){
  sudo modprobe nbd max_part=16
  sudo qemu-nbd --discard=unmap --detect-zeroes=unmap -c "$NBD" "$DISK"; sleep 2; sudo partprobe "$NBD" 2>/dev/null || true; sleep 1
  mkdir -p "$MNT"
  sudo e2fsck -fp "${NBD}p1" >/dev/null || true; sudo e2fsck -fp "${NBD}p16" >/dev/null || true
  # self-bind and make private, so nothing mounted beneath leaks into other mount namespaces
  sudo mount --bind "$MNT" "$MNT"; sudo mount --make-rprivate "$MNT"
  sudo mount "${NBD}p1" "$MNT"
  sudo mount "${NBD}p16" "$MNT/boot"
  sudo mount "${NBD}p15" "$MNT/boot/efi"
  sudo mount -t proc proc "$MNT/proc"
  sudo mount --rbind /sys "$MNT/sys"; sudo mount --make-rslave "$MNT/sys"
  sudo mount --rbind /dev "$MNT/dev"; sudo mount --make-rslave "$MNT/dev"
  sudo mkdir -p "$MNT/mnt"; sudo mount --bind "$PAY" "$MNT/mnt"
}
detach(){
  sync
  for d in mnt dev sys proc boot/efi boot; do sudo umount -R "$MNT/$d" 2>/dev/null || sudo umount -l "$MNT/$d" 2>/dev/null || true; done
  sudo umount "$MNT" 2>/dev/null || sudo umount -l "$MNT" 2>/dev/null || true
  sudo umount "$MNT" 2>/dev/null || true
  sudo qemu-nbd -d "$NBD" >/dev/null
}

stage_payload(){
  log "payload: the Labtainers distribution layout from this repository (commit $(git -C "$REPO" rev-parse --short HEAD))"
  rm -rf "$PAY/trunk" "$PAY/labtainer.tar"
  if [ "$LABTAINER_SOURCE" = upstream ]; then
    # upstream's release tar, the file the stock appliance is installed from
    curl -fsSL --retry 5 -o "$PAY/labtainer.tar" "$LABTAINER_TAR_URL"
    log "upstream release tar: sha256 $(sha256sum "$PAY/labtainer.tar" | cut -d' ' -f1)"
  else
  # A git checkout of the published branch, not the distribution tar: arm64 support is not in a
  # release, and a checkout lets the VM follow the branch with "git pull".  The paths the
  # framework uses are the same in both layouts.
  local url branch
  url="${APPLIANCE_GIT_URL:-$(git -C "$REPO" remote get-url origin)}"
  branch="${APPLIANCE_GIT_BRANCH:-$(git -C "$REPO" rev-parse --abbrev-ref HEAD)}"
  git clone -q --depth 1 --branch "$branch" "$url" "$PAY/trunk"
  git -C "$PAY/trunk" remote set-branches origin '*'
  if [ "$(git -C "$PAY/trunk" rev-parse HEAD)" != "$(git -C "$REPO" rev-parse HEAD)" ]; then
    log "note: $url $branch is at $(git -C "$PAY/trunk" rev-parse --short HEAD), not at this checkout's commit"
  fi
  fi
  cp "$HERE/provision-inner.sh" "$HERE/vbox-guest-additions.sh" "$HERE/README-appliance.txt" "$PAY/"
  echo "$ARM64_REGISTRY" > "$PAY/arm64_registry"
  "$HERE/fetch-guest-additions.sh" "$PAY"
  if [ ! -f "$VM/noble-server-cloudimg-arm64.img" ]; then
    log "download the Ubuntu 24.04 arm64 cloud image"
    curl -fsSL -o "$VM/noble-server-cloudimg-arm64.img.part" "$IMG_URL"
    mv "$VM/noble-server-cloudimg-arm64.img.part" "$VM/noble-server-cloudimg-arm64.img"
  fi
}

stage_provision(){
  if [ "${RESUME:-0}" = 1 ] && [ -f "$DISK" ]; then
  log "provision: resume on the existing disk"
  else
  log "provision: prepare the disk (${DISK_GB}G)"
  qemu-img convert -O qcow2 "$VM/noble-server-cloudimg-arm64.img" "$DISK"
  qemu-img resize -q "$DISK" "${DISK_GB}G"
  sudo modprobe nbd max_part=16
  sudo qemu-nbd -c "$NBD" "$DISK"; sleep 2; sudo partprobe "$NBD" 2>/dev/null || true; sleep 1
  sudo growpart "$NBD" 1
  sudo e2fsck -fp "${NBD}p1" >/dev/null || true
  sudo resize2fs "${NBD}p1"
  sudo qemu-nbd -d "$NBD" >/dev/null; sleep 1
  fi
  attach; trap detach EXIT
  # name resolution inside the chroot: the image's resolv.conf is a symlink to the resolved stub
  sudo test -e "$MNT/etc/resolv.conf.image" -o -L "$MNT/etc/resolv.conf.image" || sudo mv "$MNT/etc/resolv.conf" "$MNT/etc/resolv.conf.image"
  sudo cp -L /etc/resolv.conf "$MNT/etc/resolv.conf"
  log "provision: install inside the arm64 chroot"
  sudo chroot "$MNT" /bin/bash /mnt/provision-inner.sh
  sudo rm -f "$MNT/etc/resolv.conf"; sudo mv "$MNT/etc/resolv.conf.image" "$MNT/etc/resolv.conf"
  sudo df -h "$MNT" | tail -1
  trap - EXIT; detach
  log "provision done"
}

stage_finalize(){
  attach; trap detach EXIT
  if [ "$LABTAINER_SOURCE" = upstream ]; then
    log "upstream install: no images are staged"
  elif ls "$SEED_DIR"/*.tar >/dev/null 2>&1; then
    sudo mkdir -p "$MNT/var/lib/labtainer-seed"
    for t in "$SEED_DIR"/*.tar; do log "seed image $(basename "$t")"; sudo cp "$t" "$MNT/var/lib/labtainer-seed/"; done
  else
    log "no image tar files in $SEED_DIR: the appliance ships with an empty Docker image store"
  fi
  # Boot on EFI firmware with empty NVRAM (a fresh VirtualBox import).  The cloud image has shim
  # as the removable-media fallback (/EFI/BOOT/BOOTAA64.EFI) but no grub beside it.
  if [ -f "$MNT/boot/efi/EFI/ubuntu/grubaa64.efi" ]; then
    sudo cp -a "$MNT/boot/efi/EFI/ubuntu/grubaa64.efi" "$MNT/boot/efi/EFI/BOOT/grubaa64.efi"
  fi
  # If the firmware still lands in the UEFI Shell, it runs \startup.nsh after a countdown.
  printf '%s\n' \
    '@echo -off' \
    'echo "Labtainers: chainloading GRUB from the EFI system partition"' \
    'for %m run (0 9)' \
    '  if exist fs%m:\EFI\ubuntu\grubaa64.efi then' \
    '    fs%m:' \
    '    \EFI\ubuntu\grubaa64.efi' \
    '  endif' \
    'endfor' \
    'echo "startup.nsh: no filesystem with \EFI\ubuntu\grubaa64.efi (run: map -r)"' \
    | sudo tee "$MNT/boot/efi/startup.nsh" >/dev/null
  sudo fstrim -v "$MNT/boot" || true; sudo fstrim -v "$MNT" || true
  trap - EXIT; detach
  sudo qemu-nbd --discard=unmap --detect-zeroes=unmap -c "$NBD" "$DISK"; sleep 2; sudo partprobe "$NBD" 2>/dev/null || true; sleep 1
  sudo zerofree "${NBD}p1" || true; sudo zerofree "${NBD}p16" || true
  sudo qemu-nbd -d "$NBD" >/dev/null; sleep 1
  log "finalize: compress to $OUT/$NAME.qcow2"
  qemu-img convert -c -O qcow2 "$DISK" "$OUT/$NAME.qcow2"
  (cd "$OUT" && sha256sum "$NAME.qcow2" > "$NAME.qcow2.sha256")
  log "finalize done"
}

stage_package(){
  log "package: stream-optimized VMDK"
  qemu-img convert -O vmdk -o subformat=streamOptimized "$OUT/$NAME.qcow2" "$OUT/$NAME-disk1.vmdk"
  "$HERE/build-ova.sh"
  python3 "$HERE/build-utm.py"
  rm -f "$OUT/$NAME-disk1.vmdk" "$OUT/$NAME.ovf" "$OUT/$NAME.mf"
  cp "$HERE/README-appliance.txt" "$OUT/README.txt"
  (cd "$OUT" && ls -la && cat ./*.sha256)
}

stage_check(){ NBD="$NBD" "$HERE/check-appliance.sh" "$OUT/$NAME.qcow2"; }

case "$STAGE" in
  payload)   stage_payload ;;
  provision) stage_provision ;;
  finalize)  stage_finalize ;;
  package)   stage_package ;;
  check)     stage_check ;;
  all)       stage_payload; stage_provision; stage_finalize; stage_check; stage_package ;;
  *) echo "usage: $0 [all|payload|provision|finalize|check|package]"; exit 2 ;;
esac
log "$STAGE: complete"
