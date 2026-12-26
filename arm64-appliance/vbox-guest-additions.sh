#!/bin/bash
#
# Inside the arm64 chroot: install the VirtualBox Guest Additions so the OVA has a shared
# clipboard and display resize.  The kernel modules are built for the appliance kernel(s), not
# for "uname -r" (in a chroot, the build host's kernel).  Under UTM there is no VirtualBox
# device: the services exit and spice-vdagent does the clipboard.
#
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
RUN=/mnt/VBoxLinuxAdditions-arm64.run
[ -s "$RUN" ] || { echo "$RUN missing (run fetch-guest-additions.sh on the host)"; exit 1; }
KVERS=$(ls /lib/modules/)
for k in $KVERS; do [ -d "/lib/modules/$k/build" ] || { echo "no kernel headers for $k (linux-headers-$k)"; exit 1; }; done
apt-get install -y -q --no-install-recommends libelf-dev bzip2 >/dev/null 2>&1 || true
KVER_MAIN=$(echo "$KVERS" | head -1)
# The exit status is non-zero in a chroot (nothing can be loaded into the running kernel);
# the modules are checked below instead.
TARGET_VER="$KVER_MAIN" sh "$RUN" --nox11 --accept -- --no-cleanup >/var/log/vboxadd-install-chroot.log 2>&1 || true
[ -x /sbin/rcvboxadd ] || { echo "Guest Additions did not install:"; tail -20 /var/log/vboxadd-install-chroot.log; exit 1; }
# Ubuntu's 6.8 arm64 kernel has CONFIG_PAGE_SHIFT, which the Additions' iprt/param.h expects only
# from 6.9; accept either so the page-size helpers compile.
find /opt/VBoxGuestAdditions-*/src -name param.h -path '*/include/iprt/*' -exec \
  sed -i 's/RTLNX_VER_MIN(6,9,0)/(RTLNX_VER_MIN(6,9,0) || defined(CONFIG_PAGE_SHIFT))/' {} +
for k in $KVERS; do
  if ! ls /lib/modules/"$k"/misc/vboxguest.ko* >/dev/null 2>&1; then
    echo "building Guest Additions modules for kernel $k"
    /sbin/rcvboxadd quicksetup "$k" >>/var/log/vboxadd-install-chroot.log 2>&1 || true
  fi
  ls /lib/modules/"$k"/misc/vboxguest.ko* >/dev/null 2>&1 || { echo "vboxguest.ko for $k was not built:"; tail -30 /var/log/vboxadd-install-chroot.log; exit 1; }
  depmod "$k"
done
systemctl enable vboxadd.service vboxadd-service.service >/dev/null 2>&1 || true
[ -x /usr/bin/VBoxClient ] && [ -f /etc/xdg/autostart/vboxclient.desktop ] || { echo "VBoxClient or its autostart entry is missing"; exit 1; }
echo "GUEST ADDITIONS OK: $(ls /lib/modules/*/misc/ | tr '\n' ' ')"
