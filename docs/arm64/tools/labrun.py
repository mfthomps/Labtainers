#!/usr/bin/env python3
# labrun.py <arch> <lab> [keep]
# Build one lab with rebuild.py -b -L, start it with labtainer -q -r, check each container
# (architecture, systemd state, capinout, a login shell), stop it, and append a JSON line to
# $RUN_DIR/results-<arch>.jsonl.  arch is arm64 or amd64; on an x86_64 host arm64 runs under
# qemu-user emulation (DOCKER_DEFAULT_PLATFORM).  Needs LABTAINER_DIR and an X display (DISPLAY).
# Removes the lab's images afterwards unless a third argument is given.
import json, os, subprocess, sys, time, glob, re
W=os.environ['LABTAINER_DIR']; S=os.environ.get('RUN_DIR', os.getcwd())
arch, lab = sys.argv[1], sys.argv[2]
keep = len(sys.argv) > 3
env = dict(os.environ, LABTAINER_DIR=W, DISPLAY=os.environ.get('DISPLAY', ':0'), PATH='./bin:'+os.environ['PATH'])
if arch == 'arm64': env['DOCKER_DEFAULT_PLATFORM']='linux/arm64'
else: env.pop('DOCKER_DEFAULT_PLATFORM', None)
SD=W+'/scripts/labtainer-student'
def run(cmd, t=1800, cwd=SD):
    try:
        p=subprocess.run(cmd, shell=True, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=t)
        return p.returncode, p.stdout.decode(errors='replace')
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or b'').decode(errors='replace')+'\nTIMEOUT'
want_arch = 'aarch64' if arch=='arm64' else 'x86_64'
host = os.uname().machine
mode = 'native' if host == want_arch else 'emulated (qemu-user on %s)' % host
host_cgroup = 'v2' if subprocess.run('stat -fc %T /sys/fs/cgroup', shell=True, stdout=subprocess.PIPE).stdout.decode().strip() == 'cgroup2fs' else 'v1'
r={'lab':lab,'arch':arch,'mode':mode,'host_cgroup':host_cgroup,'when':time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
log=open('%s/run-%s-%s.log' % (S, arch, lab),'w')
def L(t, o): log.write('=== %s\n%s\n' % (t, o)); log.flush()
conts=[l.split()[1] for l in open(W+'/labs/%s/config/start.config'%lab) if l.strip().startswith('CONTAINER')]
r['containers']=len(conts)
def images():
    rc,o=run("docker images --format '{{.Repository}}' | grep -E '^%s\\.[^/]+\\.student$'" % re.escape(lab)); return [x for x in o.split() if x]
# build
ok=False
for n in (1,2):
    rc,o=run('./bin/rebuild.py -b -L %s' % lab, 2400); L('build %d rc=%s'%(n,rc), o[-6000:])
    im=images()
    archs=[run("docker image inspect -f '{{.Architecture}}' %s" % i)[1].strip() for i in im]
    if len(im)>=len(conts) and all(a==arch for a in archs): ok=True; break
r['built']=ok; r['images']=len(images())
if not ok:
    try: L('end of logs/docker_build.log', open(W+'/logs/docker_build.log', errors='replace').read()[-5000:])
    except Exception as e: L('logs/docker_build.log', str(e))
if ok:
    sizes={}
    for i in images(): sizes[i]=run("docker image inspect -f '{{.Size}}' %s" % i)[1].strip()
    r['image_bytes']=sizes
    for f in glob.glob(os.path.expanduser('~/labtainer_xfer/%s/*.lab' % lab)): 
        if 'walkthrough' not in f: os.remove(f)
    rc,o=run('timeout -k 10 420 ./bin/labtainer %s -q -r' % lab, 460); L('start rc=%s'%rc, o[-4000:]); r['start_rc']=rc
    time.sleep(20 if arch=='arm64' else 8)
    rc,o=run("docker ps --format '{{.Names}}' | grep -E '^%s\\.'" % re.escape(lab)); up=[x for x in o.split() if x]
    r['running']=len(up); st={}; good=0
    # Ubuntu 16.04 and CentOS 7 containers need the cgroup v1 hierarchy for systemd; on a cgroup v2
    # host their systemd state is recorded as skipped, not as a failure.
    probe = 'echo ARCH=$(uname -m); echo SYSD=$(systemctl is-system-running 2>/dev/null | head -1); . /etc/os-release 2>/dev/null; echo OS=$ID$VERSION_ID; echo CAP=$(file -L /usr/sbin/capinout 2>/dev/null | grep -c -i -E "aarch64|x86-64"); echo SHELL=$(su - $(ls /home | head -1) -c "echo shell-ok" 2>/dev/null | tail -1)'
    sysd=[]; skipped=0
    for c in up:
        rc,o=run("docker exec %s sh -c '%s'" % (c, probe), 120)
        d=dict(re.findall(r'^([A-Z]+)=(.*)$', o, re.M)); st[c.split('.')[1]]=d
        if d.get('ARCH')==want_arch: good+=1
        legacy = d.get('OS','') in ('ubuntu16.04','centos7')
        if legacy and host_cgroup=='v2': skipped+=1
        else: sysd.append(d.get('SYSD','') in ('running','degraded'))
    r['state']=st; r['started']= (len(up)>=len(conts) and good==len(up))
    if sysd: r['systemd']= 'running' if all(sysd) else ('partial' if any(sysd) else 'not running')
    else: r['systemd']= 'skipped (cgroup v2 host)' if skipped else 'not checked'
    if sysd and skipped: r['systemd']+='; %d container(s) skipped (cgroup v2 host)' % skipped
    r['exercised']= bool(st) and all(v.get('SHELL')=='shell-ok' for v in st.values())
    # the lab's steps, where a script for them exists (steps/<lab>.sh); NO_SYSTEMD=1 tells it to
    # start by hand what the missing systemd would have started, and it reports that on a
    # HAND-STARTED: line
    steps=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'steps', lab+'.sh')
    if os.path.isfile(steps) and up and not os.environ.get('NO_STEPS'):
        env['NO_SYSTEMD']='1' if skipped else '0'
        rc,o=run('bash %s' % steps, 900); L('steps rc=%s'%rc, o[-8000:])
        r['steps']='done' if rc==0 else 'rc=%s' % rc
        r['steps_tail']=o[-1500:]
        hs=[l.split(':',1)[1].strip() for l in o.split('\n') if l.startswith('HAND-STARTED:')]
        if hs: r['hand_started']=hs
    else: r['steps']='none'
    rc,o=run('timeout -k 10 600 ./bin/stoplab %s' % lab, 640); L('stop rc=%s'%rc, o[-3000:])
    labs=[f for f in glob.glob(os.path.expanduser('~/labtainer_xfer/%s/*.lab' % lab)) if 'walkthrough' not in f]
    r['stopped']= len(labs)>0
    os.makedirs('%s/lab-%s' % (S, arch), exist_ok=True)
    for f in labs: run('cp "%s" %s/lab-%s/' % (f, S, arch))
    run("docker ps -aq --filter name='^%s\\.' | xargs -r docker rm -f" % re.escape(lab))
    if not keep:
        for i in images(): run('docker rmi -f %s %s.tmp' % (i,i))
open('%s/results-%s.jsonl' % (S, arch),'a').write(json.dumps(r)+'\n')
print(json.dumps({k:v for k,v in r.items() if k not in ('state','image_bytes','steps_tail')}))
