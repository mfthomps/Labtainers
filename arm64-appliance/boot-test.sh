#!/bin/bash
#
# Boot the appliance under QEMU and report what came up.  On an x86_64 host this is full system
# emulation (TCG) and slow: allow 20 to 40 minutes to reach the desktop.  The appliance file is
# not modified (the VM runs on a temporary overlay).  The display card is virtio-gpu-pci, the
# card the UTM bundle selects.
#
#   boot-test.sh <qcow2> [script]     script: run in the guest as student once the desktop is up
#                                     (DISPLAY=:0), e.g. lab-test.sh; its output is printed
#   KEEP=1     leave the VM running (pid in $T/qemu.pid) instead of powering it off
#   T=<dir>    work directory (default: a new temporary directory)
#   SSH_PORT=<n>  forward 127.0.0.1:<n> on the host to the guest's sshd
#   CPUS / MEM_MB  (default 4 / 6144), WAIT_MIN boot wait in minutes (default 60)
# Needs: qemu-system-aarch64, AAVMF firmware (qemu-efi-aarch64), python3.
#
set -euo pipefail
Q="$(readlink -f "${1:?qcow2}")"; SCRIPT="${2:-}"
T="${T:-$(mktemp -d)}"; CPUS="${CPUS:-4}"; MEM_MB="${MEM_MB:-6144}"; WAIT_MIN="${WAIT_MIN:-60}"
mkdir -p "$T"
CODE=/usr/share/AAVMF/AAVMF_CODE.fd; VARS=/usr/share/AAVMF/AAVMF_VARS.fd
[ -f "$CODE" ] || { echo "AAVMF firmware not found (apt install qemu-efi-aarch64)"; exit 1; }
cp "$VARS" "$T/vars.fd"
# an overlay already in $T is used as it is (e.g., one with image tar files in /var/lib/labtainer-seed)
[ -f "$T/overlay.qcow2" ] || qemu-img create -q -f qcow2 -b "$Q" -F qcow2 "$T/overlay.qcow2"
ACCEL="tcg,thread=multi"; CPU=max
if [ "$(uname -m)" = aarch64 ] && [ -w /dev/kvm ]; then ACCEL=kvm; CPU=host; fi
qemu-system-aarch64 -machine virt -cpu $CPU -accel $ACCEL -smp "$CPUS" -m "$MEM_MB" \
  -drive if=pflash,format=raw,readonly=on,file="$CODE" -drive if=pflash,format=raw,file="$T/vars.fd" \
  -drive if=none,id=hd0,file="$T/overlay.qcow2",format=qcow2 -device virtio-blk-pci,drive=hd0 \
  -device virtio-gpu-pci -device qemu-xhci -device usb-kbd -device usb-tablet \
  -netdev user,id=n0${SSH_PORT:+,hostfwd=tcp:127.0.0.1:$SSH_PORT-:22} -device virtio-net-pci,netdev=n0 \
  -device virtio-serial-pci -chardev socket,path="$T/qga.sock",server=on,wait=off,id=qga0 \
  -device virtserialport,chardev=qga0,name=org.qemu.guest_agent.0 \
  -qmp unix:"$T/qmp.sock",server=on,wait=off -display none -serial file:"$T/serial.log" \
  -daemonize -pidfile "$T/qemu.pid"
echo "VM started, pid $(cat "$T/qemu.pid"), work directory $T"
T="$T" SCRIPT="$SCRIPT" WAIT_MIN="$WAIT_MIN" KEEP="${KEEP:-0}" PYTHONUNBUFFERED=1 python3 - <<'PY'
import base64, json, os, socket, sys, time
T=os.environ['T']; script=os.environ.get('SCRIPT'); wait=int(os.environ['WAIT_MIN'])*60
def qmp(cmd, **args):
    s=socket.socket(socket.AF_UNIX); s.connect(T+'/qmp.sock'); f=s.makefile('rw')
    f.readline(); f.write(json.dumps({'execute':'qmp_capabilities'})+'\n'); f.flush(); f.readline()
    f.write(json.dumps({'execute':cmd,'arguments':args})+'\n'); f.flush()
    while True:
        r=json.loads(f.readline())
        if 'return' in r or 'error' in r: s.close(); return r
class GA:
    def __init__(self):
        self.s=socket.socket(socket.AF_UNIX); self.s.connect(T+'/qga.sock'); self.s.settimeout(20); self.buf=b''
    def call(self, cmd, **args):
        m={'execute':cmd}
        if args: m['arguments']=args
        self.s.sendall(json.dumps(m).encode()+b'\n')
        while b'\n' not in self.buf: self.buf+=self.s.recv(65536)
        line,self.buf=self.buf.split(b'\n',1)
        return json.loads(line.lstrip(b'\xff'))
    def sync(self):
        n=int(time.time())
        try:
            r=self.call('guest-sync', id=n); return r.get('return')==n
        except Exception:
            self.buf=b''; return False
    def run(self, argv, data=None, timeout=3600, follow=None):
        a={'path':argv[0],'arg':argv[1:],'capture-output':True}
        if data is not None: a['input-data']=base64.b64encode(data.encode()).decode()
        pid=self.call('guest-exec', **a)['return']['pid']; t0=time.time(); seen=0
        while time.time()-t0<timeout:
            if follow:   # print what the script has written so far
                p2=self.call('guest-exec', path='/bin/cat', arg=[follow], **{'capture-output':True})['return']['pid']; time.sleep(3)
                r2=self.call('guest-exec-status', pid=p2)['return']
                if r2.get('exited'):
                    o=base64.b64decode(r2.get('out-data','')).decode(errors='replace')
                    if len(o)>seen: print(o[seen:], end='', flush=True); seen=len(o)
            r=self.call('guest-exec-status', pid=pid)['return']
            if r['exited']:
                out=base64.b64decode(r.get('out-data','')).decode(errors='replace')+base64.b64decode(r.get('err-data','')).decode(errors='replace')
                return r.get('exitcode'), out
            time.sleep(30 if follow else 5)
        return None, 'timeout'
def shot(name):
    qmp('screendump', filename=T+'/'+name+'.ppm'); print('screendump', T+'/'+name+'.ppm')
t0=time.time(); ga=None
while time.time()-t0<wait:
    try:
        ga=GA()
        if ga.sync(): break
    except Exception: pass
    ga=None; time.sleep(20)
if ga is None:
    shot('no-agent'); print('RESULT: the guest agent did not answer in %d minutes (see %s/serial.log)' % (wait/60, T)); sys.exit(1)
print('guest agent up after %d s' % (time.time()-t0))
desk=False
while time.time()-t0<wait:
    rc,out=ga.run(['/bin/sh','-c','pgrep -u student gnome-shell >/dev/null && ls /tmp/.X11-unix/X0'])
    if rc==0: desk=True; break
    time.sleep(30)
print('desktop (gnome-shell of student, X display :0): %s after %d s' % ('UP' if desk else 'NOT UP', time.time()-t0))
time.sleep(60); shot('desktop')
checks='''uname -m; cat /proc/cmdline
systemctl is-active gdm docker spice-vdagentd qemu-guest-agent 2>&1 | tr "\\n" " "; echo
loginctl show-session $(loginctl list-sessions --no-legend | awk '$3=="student"{print $1; exit}') -p Type -p Desktop -p State 2>&1 | tr "\\n" " "; echo
stat -fc %T /sys/fs/cgroup; ls /sys/fs/cgroup | tr "\\n" " "; echo
ip -4 route show default; getent hosts ports.ubuntu.com | head -1
systemctl is-enabled ssh 2>&1; docker info --format "docker {{.ServerVersion}} cgroup v{{.CgroupVersion}} {{.CgroupDriver}}" 2>&1
pgrep -a -u student -f "gnome-shell|gnome-terminal-server|spice-vdagent" | cut -c1-90
systemctl --failed --no-legend 2>&1 | head -20
systemctl is-enabled labtainer-seed.service 2>&1; docker images --format "{{.Repository}} {{.Size}}" 2>&1 | head -30
'''
rc,out=ga.run(['/bin/bash','-s'], data=checks); print('--- guest state (rc=%s)\n%s' % (rc,out))
rc,cg=ga.run(['/usr/bin/stat','-fc','%T','/sys/fs/cgroup'])
v1 = cg.strip()=='tmpfs'
print('cgroup v1 hierarchy (/sys/fs/cgroup is tmpfs): %s (%s)' % ('yes' if v1 else 'NO', cg.strip()))
ok=desk and v1
if script:
    body=open(script).read()
    print('--- %s (output as it is written)' % script, flush=True)
    rc,out=ga.run(['/usr/bin/sudo','-iu','student','env','DISPLAY=:0','bash','-c','bash -s > /tmp/boot-test-script.log 2>&1'], data=body, timeout=10800, follow='/tmp/boot-test-script.log')
    rc2,out=ga.run(['/bin/cat','/tmp/boot-test-script.log'])
    print('--- %s (rc=%s), whole output\n%s' % (script, rc, out)); shot('after-script'); ok = ok and rc==0
if os.environ.get('KEEP')!='1':
    qmp('system_powerdown'); time.sleep(60)
    try: qmp('quit')
    except Exception: pass
print('RESULT: %s' % ('PASS' if ok else 'FAIL')); sys.exit(0 if ok else 1)
PY
