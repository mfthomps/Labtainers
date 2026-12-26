#!/bin/bash
#
# Static checks of a built appliance disk (qcow2), mounted read-only: the settings the build is
# meant to leave.  Exits non-zero on the first group with a failure.  Usage: check-appliance.sh <qcow2>
#
set -uo pipefail
Q="${1:?qcow2}"; NBD="${NBD:-/dev/nbd2}"
# in a private mount namespace, so that no host service keeps the image's filesystems mounted
if [ "${LABTAINER_APPLIANCE_NS:-}" != 1 ]; then
  exec sudo unshare -m --propagation private sudo -u "$(id -un)" env LABTAINER_APPLIANCE_NS=1 HOME="$HOME" PATH="$PATH" NBD="$NBD" bash "$0" "$@"
fi
M=$(mktemp -d); E=$(mktemp -d); fail=0
ok(){ echo "  ok    $*"; }; bad(){ echo "  FAIL  $*"; fail=1; }
t(){ local d="$1"; shift; if "$@" >/dev/null 2>&1; then ok "$d"; else bad "$d"; fi; }
cleanup(){ sudo umount "$E" 2>/dev/null; sudo umount "$M/boot" 2>/dev/null; sudo umount "$M" 2>/dev/null; sudo qemu-nbd -d "$NBD" >/dev/null 2>&1; rmdir "$M" "$E" 2>/dev/null; }
trap cleanup EXIT
sudo modprobe nbd max_part=16
sudo qemu-nbd -r -c "$NBD" "$Q" || exit 1; sleep 2; sudo partprobe "$NBD" 2>/dev/null; sleep 1
sudo mount -o ro,noload "${NBD}p1" "$M" || exit 1
sudo mount -o ro,noload "${NBD}p16" "$M/boot" || exit 1
sudo mount -o ro "${NBD}p15" "$E" || exit 1
H=$M/home/student; T=$H/labtainer/trunk
echo "check $Q"
t "arm64 userland"                          sh -c "file -L $M/usr/bin/dpkg | grep -q aarch64"
t "user student"                            grep -q '^student:' $M/etc/passwd
t "student in docker and sudo groups"       sh -c "grep -E '^(docker|sudo):' $M/etc/group | grep -c student | grep -q 2"
t "GNOME desktop (gnome-shell, gdm3)"       test -x $M/usr/bin/gnome-shell -a -x $M/usr/sbin/gdm3
t "no other desktop session installed"      sh -c "! ls $M/usr/share/xsessions | grep -v -E '^(ubuntu|gnome)'"
t "gdm automatic login as student"          grep -q '^AutomaticLogin=student' $M/etc/gdm3/custom.conf
t "gdm X11 session (WaylandEnable=false)"   grep -q '^WaylandEnable=false' $M/etc/gdm3/custom.conf
t "docker-ce installed"                     test -x $M/usr/bin/dockerd
t "framework python venv with docker module" sh -c "ls $M/opt/labtainer/venv/lib/python3*/site-packages | grep -q '^docker$'"
t "Labtainers tree and links"               test -d $T/scripts/labtainer-student/bin -a -L $H/labtainer/labtainer-student -a -L $H/labtainer/labtainer-instructor
t "labs present"                            test -f $T/labs/telnetlab/config/start.config
if [ -d $T/.git ]; then
echo "  note  Labtainers: git checkout of $(sudo git -C $T rev-parse --abbrev-ref HEAD 2>/dev/null) at $(sudo git -C $T rev-parse --short HEAD 2>/dev/null)"
t "trunk is a git checkout with an https remote" sh -c "grep -q 'url = https://' $T/.git/config"
t "ARM64_REGISTRY set in labtainer.config"  grep -q -E '^[[:space:]]*ARM64_REGISTRY[[:space:]]+[^[:space:]]' $T/config/labtainer.config
t "capinout.aarch64 is an arm64 executable" sh -c "file $T/scripts/labtainer-student/lab_sys/usr/sbin/capinout.aarch64 | grep -q aarch64"
t "no scheduled update (.doupdate absent)"  test ! -e $H/labtainer/.doupdate
else
echo "  note  Labtainers: upstream release tar"
t "upstream tree: no .git, no docs/arm64, no arm64-appliance" test ! -e $T/.git -a ! -e $T/docs/arm64 -a ! -e $T/arm64-appliance
t "upstream tree: no ARM64_REGISTRY setting" sh -c "! grep -q -E '^[[:space:]]*ARM64_REGISTRY' $T/config/labtainer.config"
t "upstream tree: no capinout.aarch64"      sh -c "! ls $T/scripts/labtainer-student/lab_sys/usr/sbin/capinout.aarch64"
t "no image seed and no seed service"       sh -c "! sudo ls $M/var/lib/labtainer-seed && ! sudo ls $M/etc/systemd/system/labtainer-seed.service && ! sudo ls $M/usr/local/sbin/labtainer-seed.sh"
t "update scheduled for the first login (.doupdate, as the stock VM)" test -e $H/labtainer/.doupdate
fi
t "idle blanking and screen lock off (dconf system defaults)" test -f $M/etc/dconf/db/local
t "/boot waits for its device (x-systemd.device-timeout)" grep -q 'x-systemd.device-timeout' $M/etc/fstab
t "LABTAINER_DIR in .bashrc"                grep -q 'LABTAINER_DIR=/home/student/labtainer/trunk' $H/.bashrc
t "login terminal autostart"                test -f $H/.config/autostart/gnome-terminal.desktop
t "cgroup v1 kernel parameter in grub.cfg"  sudo grep -q 'systemd.unified_cgroup_hierarchy=0' $M/boot/grub/grub.cfg
t "spice-vdagent (UTM clipboard, resize)"   test -x $M/usr/bin/spice-vdagent
t "qemu-guest-agent"                        test -x $M/usr/sbin/qemu-ga
t "VirtualBox Guest Additions modules"      sh -c "ls $M/lib/modules/*/misc/vboxguest.ko*"
t "VBoxClient autostart (clipboard)"        test -f $M/etc/xdg/autostart/vboxclient.desktop
t "NetworkManager renders the network"      sudo grep -q 'renderer: NetworkManager' $M/etc/netplan/01-network-manager-all.yaml
t "machine-id empty (minted per clone)"     test ! -s $M/etc/machine-id
t "EFI fallback loader has grub beside it"  test -f $E/EFI/BOOT/BOOTAA64.EFI -a -f $E/EFI/BOOT/grubaa64.efi
t "startup.nsh on the EFI partition"        grep -q grubaa64 $E/startup.nsh
if [ -d $M/var/lib/labtainer-seed ]; then echo "  note  seeded images: $(ls $M/var/lib/labtainer-seed | tr '\n' ' ')"; else echo "  note  no seeded images"; fi
[ $fail = 0 ] && echo "CHECK PASSED" || echo "CHECK FAILED"
exit $fail
