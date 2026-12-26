#!/bin/bash
#
# Runs INSIDE the arm64 chroot of the Ubuntu 24.04 cloud image (see build.sh).  Installs the default
# Ubuntu GNOME desktop, Docker, and Labtainers laid out as install-labtainer.sh leaves it on the
# stock appliance: user student, ~/labtainer/trunk, the labtainer-student terminal at login.
# The payload (this repository in the distribution layout) is mounted at /mnt.
#
set -euxo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 NEEDRESTART_MODE=a
# no service starts inside the chroot
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d
U=student
H=/home/$U
# the command-not-found index, the update-notifier message and the AppStream cache are rebuilt
# after every "apt-get update", which takes up to an hour each under emulation; set their apt
# hooks aside for the build
mkdir -p /root/apt-hooks.build
for h in 50command-not-found 99update-notifier 50appstream; do
    [ -f /etc/apt/apt.conf.d/$h ] && mv /etc/apt/apt.conf.d/$h /root/apt-hooks.build/
done

# a resumed build (RESUME=1 ./build.sh provision) skips the system part once it is complete
if [ ! -f /root/.provision-system ]; then
apt-get update -q
apt-get -y -q install ca-certificates curl gnupg

# ---- Docker, as setup_scripts/install-docker-ubuntu.sh (repository for this architecture)
install -m 0755 -d /etc/apt/keyrings
curl -fsSL --retry 5 --retry-all-errors https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" > /etc/apt/sources.list.d/docker.list
apt-get update -q
apt-get -y -q install docker-ce

# ---- the default Ubuntu desktop (GNOME, gdm3), a full kernel with its headers, and what the
#      framework uses on the host (xterm, gnome-terminal, xhost, the python venv, openssh-server)
#      Firefox comes from the Mozilla apt repository: Ubuntu's firefox package installs a snap,
#      which cannot be done in a chroot (the same repository Dockerfile.labtainer.firefox3 uses).
curl -fsSL --retry 5 --retry-all-errors https://packages.mozilla.org/apt/repo-signing-key.gpg -o /etc/apt/keyrings/packages.mozilla.org.asc
echo "deb [signed-by=/etc/apt/keyrings/packages.mozilla.org.asc] https://packages.mozilla.org/apt mozilla main" > /etc/apt/sources.list.d/mozilla.list
printf 'Package: *\nPin: origin packages.mozilla.org\nPin-Priority: 1000\n' > /etc/apt/preferences.d/mozilla
apt-get update -q
apt-get -y -q install ubuntu-desktop-minimal firefox gnome-terminal xterm x11-xserver-utils xauth dbus-x11 \
    linux-generic python3-venv python3-pip openssh-server build-essential git curl wget vim less zip unzip \
    net-tools evince
# keep only kernels that have their headers (the Guest Additions modules are built for each)
for k in $(ls /lib/modules); do
    if [ ! -d /lib/modules/$k/build ]; then
        apt-get -y -q purge "linux-image-$k" "linux-modules-$k" || true
        rm -rf "/lib/modules/$k"
    fi
done
# ---- guest integration: clipboard and display resize under UTM/QEMU (SPICE), guest agent
apt-get -y -q install spice-vdagent qemu-guest-agent

# ---- the user of the stock appliance
groupadd -f docker
useradd -m -s /bin/bash -G sudo,docker $U
echo "$U:password123" | chpasswd

# ---- gdm: log the user in at boot; an X11 session (the SPICE and VirtualBox clipboard agents
#      and the lab containers' X11 clients need Xorg, not Wayland)
cat > /etc/gdm3/custom.conf <<'X'
[daemon]
AutomaticLoginEnable=true
AutomaticLogin=student
WaylandEnable=false

[security]

[xdmcp]

[chooser]

[debug]
X
mkdir -p /var/lib/AccountsService/users
cat > /var/lib/AccountsService/users/$U <<'X'
[User]
Session=ubuntu-xorg
XSession=ubuntu-xorg
SessionType=x11
SystemAccount=false
X
# no first-login wizard
apt-get -y -q purge gnome-initial-setup || true
mkdir -p $H/.config; echo yes > $H/.config/gnome-initial-setup-done
systemctl set-default graphical.target
systemctl enable gdm3 docker containerd qemu-guest-agent ssh || true

# ---- cloud-init: no cloud metadata probing on a laptop; the desktop's NetworkManager does DHCP (NAT)
cat > /etc/cloud/cloud.cfg.d/90_dpkg.cfg <<'X'
datasource_list: [ NoCloud, None ]
X
cat > /etc/cloud/cloud.cfg.d/99-labtainer.cfg <<'X'
network: {config: disabled}
X
mkdir -p /var/lib/cloud/seed/nocloud
printf 'instance-id: labtainer-arm64-001\nlocal-hostname: labtainer\n' > /var/lib/cloud/seed/nocloud/meta-data
cat > /var/lib/cloud/seed/nocloud/user-data <<'X'
#cloud-config
hostname: labtainer
manage_etc_hosts: true
growpart: {mode: auto, devices: ['/']}
resize_rootfs: true
X
rm -f /etc/netplan/50-cloud-init.yaml
cat > /etc/netplan/01-network-manager-all.yaml <<'X'
network:
  version: 2
  renderer: NetworkManager
X
chmod 600 /etc/netplan/01-network-manager-all.yaml
systemctl disable systemd-networkd-wait-online.service 2>/dev/null || true
echo labtainer > /etc/hostname

# ---- kernel command line: the cgroup v1 hierarchy that Ubuntu 16.04 lab containers need.
#      install-docker-ubuntu.sh edits "quiet splash" in /etc/default/grub; the cloud image sets
#      its command line in grub.d, so add it there.
cat > /etc/default/grub.d/99-labtainer.cfg <<'X'
GRUB_CMDLINE_LINUX_DEFAULT="$GRUB_CMDLINE_LINUX_DEFAULT systemd.unified_cgroup_hierarchy=0"
X
update-grub || true
if ! grep -q 'systemd.unified_cgroup_hierarchy=0' /boot/grub/grub.cfg; then
    sed -i -E '/^[[:space:]]*linux[[:space:]]/ s/$/ systemd.unified_cgroup_hierarchy=0/' /boot/grub/grub.cfg
fi
grep -q 'systemd.unified_cgroup_hierarchy=0' /boot/grub/grub.cfg
touch /root/.provision-system
fi

# ---- /boot and /boot/efi: on a slow host (an emulated CPU) their devices can take longer than
#      the default 90 s to appear, and the boot then ends in emergency mode
grep -q 'x-systemd.device-timeout' /etc/fstab || sed -i -E '/^LABEL=(BOOT|UEFI)[[:space:]]/ s/^([^[:space:]]+[[:space:]]+[^[:space:]]+[[:space:]]+[^[:space:]]+[[:space:]]+)([^[:space:]]+)/\1\2,x-systemd.device-timeout=600/' /etc/fstab

# ---- the python environment of the framework scripts, as install-docker-ubuntu.sh
mkdir -p /opt/labtainer/venv
python3 -m venv /opt/labtainer/venv
/opt/labtainer/venv/bin/python3 -m pip install -q 'requests<2.29.0' 'urllib3<2.0'
/opt/labtainer/venv/bin/python3 -m pip install -q netaddr parse python-dateutil docker

# ---- Labtainers.  /mnt/labtainer.tar: upstream's release, unpacked in the home directory as on
#      the stock appliance.  Otherwise /mnt/trunk: a git checkout of the arm64 branch.
#      Then what install-labtainer.sh and vm-profile-add.sh leave (those scripts start Docker,
#      pull images, need a desktop session and reboot, so their steps are replayed here).
rm -rf $H/labtainer; cp /etc/skel/.bashrc /etc/skel/.profile $H/
if [ -f /mnt/labtainer.tar ]; then
    SRC=upstream
    tar xf /mnt/labtainer.tar -C $H
else
    SRC=branch
    mkdir -p $H/labtainer
    cp -a /mnt/trunk $H/labtainer/trunk
    cp $H/labtainer/trunk/setup_scripts/install-labtainer.sh $H/labtainer/
    ln -sfn trunk/setup_scripts/update-labtainer.sh $H/labtainer/update-labtainer.sh
    ln -sfn trunk/setup_scripts/update-designer.sh $H/labtainer/update-designer.sh
fi
mkdir -p $H/labtainer/trunk/logs $H/labtainer_xfer
ln -sfn trunk/scripts/labtainer-student $H/labtainer/labtainer-student
ln -sfn trunk/scripts/labtainer-instructor $H/labtainer/labtainer-instructor
ln -sf $H/labtainer/trunk/setup_scripts/update-labtainer.sh $H/labtainer/trunk/scripts/labtainer-student/bin/update-labtainer.sh
[ -f $H/labtainer/trunk/docs/student/labtainer-student.pdf ] && cp $H/labtainer/trunk/docs/student/labtainer-student.pdf $H/labtainer/trunk/scripts/labtainer-student/ || true
# .bashrc, as install-labtainer.sh and install-docker-ubuntu.sh
cat >> $H/.bashrc <<'X'
    if [[ ":$PATH:" != *":./bin:"* ]]; then 
        export PATH="${PATH}:./bin:/home/student/labtainer/trunk/scripts/designer/bin"
    fi
    export LABTAINER_DIR=/home/student/labtainer/trunk
    #
    # Labtainer Aliases
    alias vncstart="vncserver -local :1"
    alias vncstop="vncserver -kill :1"
    alias vncrestart="vncstop && vncstart"
    alias dex="sudo docker exec -it"
    alias cdlab="cd $LABTAINER_DIR/scripts/labtainer-student/"
source $LABTAINER_DIR/setup_scripts/lab-completion.bash
X
# the login terminal, README and desktop links of the stock VM, as setup_scripts/vm-profile-add.sh
echo 'rm -f $HOME/labtainer/.did_message' >> $H/.profile
echo 'export PATH=${PATH}:./bin' >> $H/.profile
mkdir -p $H/.config/autostart $H/Desktop
cp $H/labtainer/trunk/setup_scripts/gnome-terminal.desktop $H/.config/autostart/
ln -sfn $H/labtainer/trunk/docs/student/labtainer-student.pdf $H/Desktop/labtainer-student.pdf
ln -sfn $H/labtainer_xfer $H/Desktop/labtainer_xfer
# its gsettings (no idle blanking, no screen lock, quiet network applet) as system defaults:
# gsettings needs a session
mkdir -p /etc/dconf/profile /etc/dconf/db/local.d
printf 'user-db:user\nsystem-db:local\n' > /etc/dconf/profile/user
cat > /etc/dconf/db/local.d/00-labtainer <<'X'
[org/gnome/desktop/session]
idle-delay=uint32 0
[org/gnome/desktop/screensaver]
lock-enabled=false
[org/gnome/settings-daemon/plugins/power]
power-button-action='suspend'
[org/gnome/nm-applet]
disable-disconnected-notifications=true
disable-connected-notifications=true
X
dconf update
if [ $SRC = upstream ]; then
# upstream's update at the first login, as on the stock appliance
touch $H/labtainer/.doupdate
cat >> $H/.bashrc <<'X'
   if [ -f /home/student/labtainer/.doupdate ]; then
       rm -f $HOME/labtainer/.doupdate
       $HOME/labtainer/update-labtainer.sh
   fi
   if [ ! -f $HOME/labtainer/.did_message ]; then
       clear
       cat README
       touch $HOME/labtainer/.did_message
   fi
X
else
# no update is scheduled: update-labtainer.sh would replace the checkout with the amd64 release
cat >> $H/.bashrc <<'X'
   if [ "$(systemctl is-active labtainer-seed.service 2>/dev/null)" = activating ]; then
       echo "The lab images shipped in this VM are still being loaded into Docker (first boot only)."
       echo "Labs start once this prints \"inactive\":   systemctl is-active labtainer-seed.service"
   fi
   if [ ! -f $HOME/labtainer/.did_message ]; then
       clear
       cat README
       touch $HOME/labtainer/.did_message
   fi
X
# the arm64 registry (see docs/arm64/README.md)
REG="$(cat /mnt/arm64_registry)"
sed -i -E "s|^([[:space:]]*)#?ARM64_REGISTRY.*|\1ARM64_REGISTRY $REG|" $H/labtainer/trunk/config/labtainer.config
grep -q "ARM64_REGISTRY $REG" $H/labtainer/trunk/config/labtainer.config
# capinout for this architecture (capinout.aarch64)
(cd $H/labtainer/trunk/tool-src/capinout && sh ./mkit.sh)
test -x $H/labtainer/trunk/scripts/labtainer-student/lab_sys/usr/sbin/capinout.aarch64
fi
install -m 0644 /mnt/README-appliance.txt $H/README-appliance.txt
chown -R $U:$U $H

# ---- first boot: load any pre-staged arm64 images into Docker, then retire (branch builds)
rm -f /etc/systemd/system/labtainer-seed.service /etc/systemd/system/multi-user.target.wants/labtainer-seed.service /usr/local/sbin/labtainer-seed.sh
rm -rf /var/lib/labtainer-seed
if [ $SRC = branch ]; then
cat > /usr/local/sbin/labtainer-seed.sh <<'X'
#!/bin/bash
set -u
for t in /var/lib/labtainer-seed/*.tar; do
  [ -f "$t" ] || continue
  docker load -i "$t" && rm -f "$t"
done
rmdir /var/lib/labtainer-seed 2>/dev/null || true
systemctl disable labtainer-seed.service || true
X
chmod +x /usr/local/sbin/labtainer-seed.sh
cat > /etc/systemd/system/labtainer-seed.service <<'X'
[Unit]
Description=Load pre-staged Labtainers arm64 images
After=docker.service
Requires=docker.service
ConditionPathExists=/var/lib/labtainer-seed

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/labtainer-seed.sh

[Install]
WantedBy=multi-user.target
X
systemctl enable labtainer-seed.service
fi

# ---- VirtualBox Guest Additions (shared clipboard and display resize in the OVA)
bash /mnt/vbox-guest-additions.sh

# ---- each clone of the appliance mints its own machine id at first boot
: > /etc/machine-id
rm -f /root/.provision-system
ln -sfn /etc/machine-id /var/lib/dbus/machine-id

mv /root/apt-hooks.build/* /etc/apt/apt.conf.d/ 2>/dev/null || true; rmdir /root/apt-hooks.build
apt-get clean; rm -rf /var/lib/apt/lists/*; rm -f /usr/sbin/policy-rc.d
echo "INNER PROVISION OK"
