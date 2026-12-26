#!/bin/bash
#
# Runs in the appliance as student (see boot-test.sh): what an upstream (release tar) install
# should show.  No lab is started: upstream publishes no arm64 lab images.
#
fail=0
ok(){ echo "PASS  $*"; }; bad(){ echo "FAIL  $*"; fail=1; }
T=$HOME/labtainer/trunk
grep -m2 -E 'Revision|Distribution created' $T/README.md
[ -f $T/README.md ] && [ ! -e $T/.git ] && [ ! -e $T/docs/arm64 ] && ok "upstream release tree in ~/labtainer/trunk" || bad "tree"
grep -E '^[[:space:]]*ARM64_REGISTRY' $T/config/labtainer.config && bad "ARM64_REGISTRY set" || ok "no ARM64_REGISTRY setting"
[ "$(stat -fc %T /sys/fs/cgroup)" = tmpfs ] && ok "cgroup v1 hierarchy" || bad "cgroup v2"
grep -q 'systemd.unified_cgroup_hierarchy=0' /proc/cmdline && ok "kernel command line has systemd.unified_cgroup_hierarchy=0" || bad "kernel parameter"
docker info --format 'docker {{.ServerVersion}} {{.Architecture}} cgroup v{{.CgroupVersion}} {{.CgroupDriver}}, images: {{.Images}}' && ok "docker answers the student (docker group)" || bad "docker"
cd $HOME/labtainer/labtainer-student || bad "labtainer-student link"
grep -c 'bin' $HOME/.bashrc $HOME/.profile
p=$(PATH=$PATH:./bin command -v labtainer); [ -n "$p" ] && ok "labtainer found on the student's PATH in the workspace: $p" || bad "labtainer not found"
ls -la $HOME/labtainer/.doupdate 2>&1
/opt/labtainer/venv/bin/python3 -c 'import docker, netaddr, parse, dateutil; print("venv modules ok")' || bad "venv"
echo "--- labtainer (no lab name)"; PATH=$PATH:./bin timeout 120 labtainer 2>&1 | head -8
[ $fail = 0 ] && echo "UPSTREAM TEST PASSED" || echo "UPSTREAM TEST FAILED"
exit $fail
