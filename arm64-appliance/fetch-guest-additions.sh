#!/bin/bash
#
# Host side: fetch the VirtualBox Guest Additions ISO, verify it against the SHA-256 that Oracle
# publishes for that release, and put the Linux arm64 installer in the payload directory ($1).
# vbox-guest-additions.sh installs it inside the arm64 chroot.
#
set -euo pipefail
PAY="${1:?payload directory}"
GA_VER="${GA_VER:-7.1.4}"
GA_SHA256="${GA_SHA256:-80c91d35742f68217cf47b13e5b50d53f54c22c485bacce41ad7fdc321649e61}"
ISO="VBoxGuestAdditions_${GA_VER}.iso"; RUN="VBoxLinuxAdditions-arm64.run"
mkdir -p "$PAY"
if [ -s "$PAY/$RUN" ] && [ "$(cat "$PAY/$RUN.version" 2>/dev/null)" = "$GA_VER" ]; then echo "$RUN $GA_VER already staged"; exit 0; fi
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
curl -fsSL --retry 3 -o "$T/$ISO" "https://download.virtualbox.org/virtualbox/$GA_VER/$ISO"
echo "$GA_SHA256  $T/$ISO" | sha256sum -c - >/dev/null || { echo "SHA-256 mismatch for $ISO, refusing"; exit 1; }
if command -v bsdtar >/dev/null; then (cd "$T" && bsdtar -xf "$ISO" "$RUN")
elif command -v isoinfo >/dev/null; then isoinfo -R -x "/$RUN" -i "$T/$ISO" > "$T/$RUN"
else M=$(mktemp -d); sudo mount -o loop,ro "$T/$ISO" "$M"; cp "$M/$RUN" "$T/$RUN"; sudo umount "$M"; rmdir "$M"; fi
[ -s "$T/$RUN" ] || { echo "could not extract $RUN from $ISO"; exit 1; }
sh "$T/$RUN" --check >/dev/null 2>&1 || { echo "$RUN failed its embedded integrity check"; exit 1; }
install -m 0644 "$T/$RUN" "$PAY/$RUN"; echo "$GA_VER" > "$PAY/$RUN.version"
echo "staged $PAY/$RUN (Guest Additions $GA_VER)"
