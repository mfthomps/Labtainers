#!/bin/bash
#
# build-bases.sh <registry> [image ...]
#
# Build the Labtainers base images for the architecture of this Docker host and tag them
# <registry>/labtainer.<name>, in dependency order.  With no image names, builds all of the
# chains that build for arm64 (see ../README.md).  Run from anywhere; needs LABTAINER_DIR.
# Writes a log per image in $LOG_DIR (default: the current directory) and prints one line each.
#
set -uo pipefail
R=${1:?registry}; shift
W=$LABTAINER_DIR/scripts/designer/workspace; B=$LABTAINER_DIR/scripts/designer/base_dockerfiles
LOG_DIR=${LOG_DIR:-$(pwd)}
ALL="ubuntu-systemd base network network.ssh wireshark firefox tap mysql java bird \
     ubuntu-systemd2 base2 network2 network.ssh2 wireshark2 netmon grader2 \
     centos-systemd centos centos.xtra lamp lamp.xtra ldap ldap-client mariadb"
[ $# -gt 0 ] && ALL="$*"
mkdir -p $W/system/var/run/sshd
# where the BIRD sources come from; the first is the one create_bird_image.sh names
BIRD_URLS=${BIRD_URLS:-"https://bird.network.cz/download https://bird.nic.cz/download"}
fail=0
for name in $ALL; do
  df=Dockerfile.labtainer.$name; args="--build-arg registry=$R"
  case $name in
    base)   args="--build-arg systemd_base=$R/labtainer.ubuntu-systemd" ;;
    base2)  args="--build-arg systemd_base=$R/labtainer.ubuntu-systemd2" ;;
    centos) args="--build-arg systemd_base=$R/labtainer.centos-systemd" ;;
    bird)   # the sources that scripts/designer/bin/create_bird_image.sh downloads
            mkdir -p $W/zip; for f in bird-2.0.7.tar.gz bird-doc-2.0.7.tar.gz; do
              gzip -t $W/zip/$f 2>/dev/null && continue
              rm -f $W/zip/$f
              for n in 1 2 3; do
                for u in $BIRD_URLS; do
                  wget -nv -O $W/zip/$f $u/$f 2>&1 | tail -2 >&2
                  gzip -t $W/zip/$f 2>/dev/null && break
                done
                gzip -t $W/zip/$f 2>/dev/null && break; rm -f $W/zip/$f; sleep 5
              done
              [ -s $W/zip/$f ] || { echo "bird FAILED (could not download $f from $BIRD_URLS)"; fail=1; continue 2; }
            done ;;
    ubuntu-systemd|ubuntu-systemd2|centos-systemd) args="" ;;
  esac
  cp $B/$df $W/
  (cd $W && docker build $args -f $df -t $R/labtainer.$name . ) > $LOG_DIR/build-$name.log 2>&1; rc=$?
  rm -f $W/$df
  if [ $rc = 0 ]; then echo "$name built $(docker image inspect -f '{{.Architecture}} {{.Size}}' $R/labtainer.$name)"; else echo "$name FAILED (see $LOG_DIR/build-$name.log)"; fail=1; fi
done
exit $fail
