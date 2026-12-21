#!/usr/bin/env python3
'''
keep_running smoke on a capture-graded lab (telnetlab: goals read telnet.stdout / ssh.stdout
captured by capinout).  A student session is typed on a pty, as a terminal would.
   capture_lab_smoke.py <labtainer_dir> <scenario: closed|open> <out.json>
closed: telnet and ssh sessions are ended before stoplab.
open:   the telnet session is still open (a monitored command is running) at stoplab.
'''
import io, json, os, pty, re, select, subprocess, sys, time, zipfile
D, SCEN, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
SD = os.path.join(D, 'scripts', 'labtainer-student'); ID = os.path.join(D, 'scripts', 'labtainer-instructor')
ENV = dict(os.environ, LABTAINER_DIR=D, PATH=os.path.join(SD, 'bin') + ':' + os.path.join(ID, 'bin') + ':' + os.environ['PATH'])
LAB = 'telnetlab'; XFER = os.path.join(os.environ['HOME'], 'labtainer_xfer', LAB)
def run(cmd, cwd=None, timeout=600):
    t0 = time.time()
    p = subprocess.run(cmd, cwd=cwd, env=ENV, input='\n' * 30, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, shell=isinstance(cmd, str))
    return p.returncode, p.stdout, round(time.time() - t0, 1)
class Term:
    def __init__(self, container):
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.execvp('docker', ['docker', 'exec', '-it', container, 'bash', '-l', '-c', 'bash'])
        self.log = ''
    def expect(self, pat, timeout=30):
        end = time.time() + timeout
        start = len(self.log)
        while time.time() < end:
            r, _, _ = select.select([self.fd], [], [], 0.5)
            if r:
                try:
                    self.log += os.read(self.fd, 4096).decode('utf-8', 'replace')
                except OSError:
                    break
            if re.search(pat, self.log[start:]):
                return True
        return False
    def send(self, s):
        os.write(self.fd, s.encode())
ev = {'dir': D, 'scenario': SCEN, 'commit': subprocess.run(['git', '-C', D, 'rev-parse', '--short', 'HEAD'], stdout=subprocess.PIPE, text=True).stdout.strip()}
for f in (os.listdir(XFER) if os.path.isdir(XFER) else []):
    if f.endswith('.lab') or '.grades.' in f or f.endswith('.previous'):
        os.remove(os.path.join(XFER, f))
subprocess.run('docker rm -f telnetlab-igrader telnetlab.client.student telnetlab.server.student; docker network rm some_network', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
rc, out, secs = run(['bin/labtainer', '-r', '-q', LAB], cwd=SD)
ev['start_exit'] = rc
time.sleep(4)
# this 2018 image's systemd does not come up on this host, so its services are started by hand (same for every tree)
subprocess.run("docker exec telnetlab.server.student bash -c 'mkdir -p /run/sshd; /usr/sbin/xinetd -stayalive; /usr/sbin/sshd'", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(2)
t = Term('telnetlab.client.student')
steps = {}
steps['shell prompt'] = t.expect(r'\$ ')
t.send('telnet 172.20.0.3\n'); steps['telnet login prompt'] = t.expect(r'login: ')
t.send('ubuntu\n'); steps['password prompt'] = t.expect(r'assword: ')
t.send('ubuntu\n'); steps['logged in over telnet'] = t.expect(r'\$ ')
t.send('cat filetoview.txt\n'); steps['file shown over telnet'] = t.expect(r'My string is: \S+')
if SCEN == 'closed':
    t.send('exit\n'); steps['telnet closed'] = t.expect(r'closed|\$ ')
    time.sleep(1)
    t.send('ssh -o StrictHostKeyChecking=no 172.20.0.3 cat filetoview.txt\n'); steps['ssh password prompt'] = t.expect(r'assword: ')
    t.send('ubuntu\n'); steps['file shown over ssh'] = t.expect(r'My string is: \S+')
    time.sleep(1)
    t.send('exit\n')
    time.sleep(1)
ev['session_steps'] = steps
ps = lambda: subprocess.run("docker exec telnetlab.client.student ps ax -o pid,pgid,stat,args | grep -E '[c]apinout|[t]elnet 172' | sed 's/  */ /g'", shell=True, stdout=subprocess.PIPE, text=True).stdout.strip().splitlines()
ev['monitored_processes_before_stop'] = ps()
rc, out, secs = run(['bin/stoplab', LAB], cwd=SD)
ev['stop_exit'] = rc; ev['stop_seconds'] = secs
ev['stop_output'] = [l for l in out.splitlines() if l.strip()][-6:]
t.expect(r'never-matches', timeout=3)
ev['terminal_tail_after_stop'] = [l for l in t.log.replace('\r', '').splitlines() if l.strip()][-4:]
labs = [f for f in os.listdir(XFER) if f.endswith('.lab')] if os.path.isdir(XFER) else []
ev['archive'] = labs
caps = {}
if labs:
    with zipfile.ZipFile(os.path.join(XFER, labs[0])) as z:
        for n in z.namelist():
            if 'client' in n and n.endswith('.zip'):
                with zipfile.ZipFile(io.BytesIO(z.read(n))) as inner:
                    for m in inner.namelist():
                        if re.search(r'\.(stdout|stdin)\.', m) and ('telnet' in m or 'ssh' in m):
                            data = inner.read(m).decode('utf-8', 'replace')
                            caps[os.path.basename(m)] = {'bytes': len(data), 'has "My string is:"': 'My string is:' in data}
ev['captures_in_client_zip'] = caps
rc, out, secs = run(['bin/gradelab', LAB], cwd=ID)
ev['gradelab_exit'] = rc
g = os.path.join(XFER, 'telnetlab.grades.txt')
ev['grades'] = [l.rstrip() for l in open(g).read().splitlines()[2:6]] if os.path.isfile(g) else None
subprocess.run('docker rm -f telnetlab.client.student telnetlab.server.student telnetlab-igrader; docker network rm SOME_NETWORK some_network', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    os.kill(t.pid, 9); os.waitpid(t.pid, 0)
except Exception:
    pass
json.dump(ev, open(OUT, 'w'), indent=1)
print(json.dumps(ev, indent=1))
