#!/usr/bin/env python3
'''
End-to-end tests of the start / stop / grade loop on a real, multi-container lab:
real containers, the real labtainer / stoplab / gradelab commands, real grading.

It drives the framework under --labtainer-dir, so the same run against two
checkouts (e.g., this branch and upstream master) compares their behaviour.
Nothing is pulled: every image of the lab, and the grader, must already be local.

    student_stability_e2e.py --labtainer-dir $LABTAINER_DIR --lab <lab> \
        --solve-cmd '<command that performs the lab as a student, lab running>' \
        --scenarios lifecycle,gui,rerun,dead,nodisplay,waitfor,ctrlc,home \
        --kill <container> --wait-for <waiter>:<peer> --evidence out.json
    student_stability_e2e.py --compare a.json b.json      (grades and archive layout of two runs)

Scenarios
  lifecycle  redo-start, solve (--solve-cmd), stoplab, gradelab; archive layout and grades recorded
  gui        resume with DISPLAY set: containers with X11 can reach the X server
  rerun      "labtainer <lab>" on the running lab: no errors, nothing restarted
  dead       kill one container, stoplab: partial archive, earlier one kept, advice, exit 1;
             then restart + stop collects everything, and it still grades the same
  nodisplay  X11 lab, DISPLAY unset: refused with advice, containers untouched (also with -r)
  waitfor    WAIT_FOR (0) on a fresh start, and where the peer (1) was parameterized by an earlier
             start, (2) fails: no hang
  ctrlc      ctrl-C during a first start, then start again: never "Done" on an unparameterized lab
  home       the lifecycle with HOME elsewhere: archive and grades land beneath $HOME

A DISPLAY with a reachable X server is required (Xvfb will do).  The lab's containers,
networks and grader are removed at the end; the lab's results directory is NOT restored,
so back it up first if it matters.
'''
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import zipfile

VENV_PY = '/opt/labtainer/venv/bin/python'
A = None
EVID = {'scenarios': []}

def log(msg):
    print(msg, flush=True)

def env(display=True, home=None):
    e = dict(os.environ)
    e['LABTAINER_DIR'] = A.labtainer_dir
    e['PATH'] = os.path.join(student_dir(), 'bin') + os.pathsep + os.path.join(instructor_dir(), 'bin') + os.pathsep + e['PATH']
    if not display:
        e.pop('DISPLAY', None)
    if home is not None:
        e['HOME'] = home
    return e

def student_dir():
    return os.path.join(A.labtainer_dir, 'scripts', 'labtainer-student')

def instructor_dir():
    return os.path.join(A.labtainer_dir, 'scripts', 'labtainer-instructor')

def run(cmd, cwd=None, e=None, timeout=900, interrupt_after=None, stdin_text='\n' * 40):
    ''' run a command (list or shell string); return (rc, output, seconds); rc None if it had to be killed '''
    t0 = time.time()
    p = subprocess.Popen(cmd, shell=isinstance(cmd, str), cwd=cwd, env=e or env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, start_new_session=True,
                         preexec_fn=lambda: signal.signal(signal.SIGINT, signal.default_int_handler))
    try:
        if interrupt_after is not None:
            try:
                p.stdin.write(stdin_text); p.stdin.flush()
            except OSError:
                pass
            time.sleep(interrupt_after)
            os.killpg(p.pid, signal.SIGINT)      # as a terminal does: the whole foreground process group
            stdin_text = None
        out, _ = p.communicate(stdin_text, timeout=timeout)
        return p.returncode, out, time.time() - t0
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        return None, out, time.time() - t0

def sh(cmd, **kw):
    return run(cmd, **kw)[1].strip()

def labtainer(*args, **kw):
    return run(['bin/labtainer'] + list(args) + [A.lab], cwd=student_dir(), **kw)

def stoplab(**kw):
    return run(['bin/stoplab', A.lab], cwd=student_dir(), **kw)

def gradelab(home=None):
    sh('docker rm -f %s-igrader' % A.lab)
    rc, out, secs = run(['bin/gradelab', A.lab], cwd=instructor_dir(), e=env(home=home))
    return rc, out, grades(home)

def xfer(home=None):
    return os.path.join(home or os.environ['HOME'], 'labtainer_xfer', A.lab)

def grades(home=None):
    ''' {student: {goal: Y/N}} from <lab>.grades.txt '''
    path = os.path.join(xfer(home), '%s.grades.txt' % A.lab)
    retval = {}
    if not os.path.isfile(path):
        return retval
    goals = None
    with open(path) as fh:
        for line in fh:
            parts = [p.strip() for p in line.rstrip('\n').split('|')]
            if len(parts) < 3:
                continue
            if parts[0] == 'Student':
                goals = parts[1:-1]
            elif goals is not None and not parts[0].startswith('='):
                retval[parts[0]] = dict(zip(goals, parts[1:-1]))
    return retval

def grades_json(home=None):
    path = os.path.join(xfer(home), '%s.grades.json' % A.lab)
    if not os.path.isfile(path):
        return None
    with open(path) as fh:
        return json.load(fh)

def compare(path_a, path_b):
    ''' the lifecycle of two evidence files: are grading outcome and archive layout the same? '''
    def life(path):
        with open(path) as fh:
            ev = json.load(fh)
        for s in ev['scenarios']:
            if s['scenario'] == 'lifecycle':
                return ev, s['details']
        sys.exit('no lifecycle in %s' % path)
    (ea, a), (eb, b) = life(path_a), life(path_b)
    print('A: %s @ %s\nB: %s @ %s' % (ea['labtainer_dir'], ea['framework_commit'], eb['labtainer_dir'], eb['framework_commit']))
    same = True
    ga, gb = list(a['grades'].values())[0], list(b['grades'].values())[0]
    print('%-16s %3s %3s' % ('goal', 'A', 'B'))
    for goal in sorted(set(ga) | set(gb)):
        print('%-16s %3s %3s %s' % (goal, ga.get(goal), gb.get(goal), '' if ga.get(goal) == gb.get(goal) else '<-- differs'))
    for what, va, vb in [('grades.txt goals', a['grades'], b['grades']),
                         ('grades.json', a['grades_json'], b['grades_json']),
                         ('archive member names', sorted(a['archive']['members']), sorted(b['archive']['members'])),
                         ('archive prefix', a['archive']['prefix'], b['archive']['prefix'])]:
        print('%-22s %s' % (what, 'identical' if va == vb else 'DIFFER'))
        if va != vb:
            same = False
            print('   A: %s\n   B: %s' % (json.dumps(va)[:600], json.dumps(vb)[:600]))
    sys.exit(0 if same else 1)

def containers():
    ''' {short name: full name} per the lab's start.config '''
    retval = {}
    with open(os.path.join(A.labtainer_dir, 'labs', A.lab, 'config', 'start.config')) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 2 and parts[0] == 'CONTAINER':
                retval[parts[1]] = '%s.%s.student' % (A.lab, parts[1])
    return retval

def x11_containers():
    retval = []
    current = None
    with open(os.path.join(A.labtainer_dir, 'labs', A.lab, 'config', 'start.config')) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 2 and parts[0] == 'CONTAINER':
                current = parts[1]
            elif len(parts) == 2 and parts[0] == 'X11' and parts[1].upper() == 'YES':
                retval.append(current)
    return retval

def networks():
    retval = []
    with open(os.path.join(A.labtainer_dir, 'labs', A.lab, 'config', 'start.config')) as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 2 and parts[0] == 'NETWORK':
                retval.append(parts[1])
    return retval

def state():
    ''' {short: (status, id, startedAt, parameterized)} '''
    retval = {}
    for short, full in containers().items():
        out = sh("docker inspect -f '{{.State.Status}} {{.Id}} {{.State.StartedAt}}' %s 2>/dev/null" % full)
        parts = out.split()
        if len(parts) != 3:
            retval[short] = ('absent', None, None, False)
            continue
        param = False
        if parts[0] == 'running':
            param = run('docker exec %s ls -d /var/labtainer/did_param' % full)[0] == 0
        retval[short] = (parts[0], parts[1][:12], parts[2], param)
    return retval

def all_running(st=None):
    st = st or state()
    return all(v[0] == 'running' for v in st.values())

def archives(home=None):
    d = xfer(home)
    if not os.path.isdir(d):
        return []
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith('.lab'))

def describe(path):
    ''' what a results archive holds '''
    info = {'path': path, 'bytes': os.path.getsize(path), 'sha256': hashlib.sha256(open(path, 'rb').read()).hexdigest()[:16]}
    with open(path, 'rb') as fh:
        info['prefix'] = fh.read(25).decode('latin-1')
    info['is_zip'] = zipfile.is_zipfile(path)
    info['members'] = {}
    if info['is_zip']:
        with zipfile.ZipFile(path) as z:
            info['testzip'] = z.testzip()
            for name in z.namelist():
                entry = {'bytes': z.getinfo(name).file_size}
                if name.endswith('.zip'):
                    import io
                    with zipfile.ZipFile(io.BytesIO(z.read(name))) as inner:
                        entry['files'] = len(inner.namelist())
                info['members'][name] = entry
    unzip = run(['unzip', '-l', path])
    info['unzip_l_rc'] = unzip[0]
    return info

def member_containers(info):
    return sorted(m.split('=')[1][:-len('.zip')] for m in info['members'] if '=' in m)

def x11_probe():
    ''' for each X11 container: can a client in it complete an X11 connection setup with the host display? '''
    num = os.environ['DISPLAY'].rsplit(':', 1)[1].split('.')[0]
    probe = ("python3 -c \"import socket,struct; s=socket.socket(socket.AF_UNIX); s.connect('/tmp/.X11-unix/X%s'); "
             "s.send(struct.pack('<BxHHHHxx',0x6c,11,0,0,0)); print('x11-setup-reply', s.recv(8)[0])\"" % num)
    results = {}
    for short in x11_containers():
        full = containers()[short]
        results[short] = {'DISPLAY in container': sh('docker exec %s printenv DISPLAY' % full),
                          '/tmp/.X11-unix': sh('docker exec %s ls -l /tmp/.X11-unix/' % full).splitlines()[-1:],
                          'probe': sh('docker exec %s %s' % (full, probe)).splitlines()[-1:]}
    ok = len(results) > 0 and all(r['probe'] == ['x11-setup-reply 1'] for r in results.values())
    return ok, results

def tail(out, n=14):
    lines = [l for l in out.replace('\x1b[1F', '').replace('\x1b[2K', '').splitlines() if l.strip()]
    return lines[-n:]

def record(name, checks, **details):
    ok = all(v for v in checks.values())
    EVID['scenarios'].append({'scenario': name, 'pass': ok, 'checks': checks, 'details': details})
    log('\n=== %s: %s ===' % (name, 'PASS' if ok else 'FAIL'))
    for k, v in checks.items():
        log('   [%s] %s' % ('ok' if v else 'XX', k))
    for k, v in details.items():
        log('   %s: %s' % (k, json.dumps(v, indent=1) if not isinstance(v, str) else v))
    return ok

def ensure_running():
    st = state()
    if all_running(st) and all(v[3] for v in st.values()):
        return
    if any(v[0] == 'absent' for v in st.values()):
        rc, out, secs = labtainer('-r', '-q')
    else:
        rc, out, secs = labtainer('-q')
    if not all_running():
        rc, out, secs = labtainer('-r', '-q')
    if not all_running():
        raise Exception('could not get the lab running:\n' + out[-1500:])

def ensure_stopped():
    if any(v[0] == 'running' for v in state().values()):
        stoplab()

# ---------------- scenarios ----------------
def lifecycle(home=None, name='lifecycle'):
    e = env(home=home)
    before_real = sorted(os.listdir(xfer())) if (home and os.path.isdir(xfer())) else None
    d = xfer(home)
    if os.path.isdir(d):
        ''' grade only this run '''
        os.makedirs(os.path.join(d, 'prev'), exist_ok=True)
        for f in os.listdir(d):
            if f.endswith('.lab') or f.endswith('.previous') or '.grades.' in f:
                if os.path.exists(os.path.join(d, 'prev', f)):
                    os.remove(os.path.join(d, 'prev', f))
                os.rename(os.path.join(d, f), os.path.join(d, 'prev', f))
    sh('docker rm -f %s-igrader' % A.lab)
    rc1, out1, secs1 = labtainer('-r', '-q', e=e)
    st = state()
    time.sleep(A.settle)
    x11_ok, x11 = x11_probe() if x11_containers() else (None, {})
    solve_rc, solve_out = None, ''
    if A.solve_cmd:
        solve_rc, solve_out, _ = run(A.solve_cmd, e=e, timeout=1800)
    rc2, out2, secs2 = stoplab(e=e)
    arch = archives(home)
    info = describe(arch[0]) if len(arch) == 1 else None
    rc3, out3, gr = gradelab(home)
    checks = {'labtainer -r exit 0': rc1 == 0,
              'every container running and parameterized after the start': all_running(st) and all(v[3] for v in st.values()),
              'stoplab exit 0': rc2 == 0,
              'stoplab names the results directory': ('Results stored in directory: %s' % d) in out2,
              'one .lab archive in %s' % d: len(arch) == 1,
              'archive is a valid zip with the "Foil click-happy students" prefix': bool(info) and info['is_zip'] and info['testzip'] is None
                         and info['prefix'].startswith('Foil click-happy students') and info['unzip_l_rc'] in (0, 1),
              'archive has one zip per container': bool(info) and member_containers(info) == sorted(containers().values()),
              'no .tmp or loose per-container zip left': not [f for f in os.listdir(d) if f.endswith('.lab.tmp') or '=' in f],
              'gradelab produced grades for one student': len(gr) == 1}
    if x11_ok is not None:
        checks['fresh start with DISPLAY set: each X11 container completes an X11 connection setup with the host display'] = x11_ok
    if A.solve_cmd:
        checks['solve command exit 0'] = solve_rc == 0
    if A.expect_all_pass:
        checks['every goal graded Y'] = len(gr) == 1 and all(v == 'Y' for v in list(gr.values())[0].values())
    if home:
        checks['grades file beneath $HOME'] = os.path.isfile(os.path.join(d, '%s.grades.txt' % A.lab))
        checks['nothing written to the real home results directory'] = before_real == (sorted(os.listdir(xfer())) if os.path.isdir(xfer()) else None)
    record(name, checks, start_seconds=round(secs1), start_tail=tail(out1, 6), solve_tail=tail(solve_out, 8), stop_output=tail(out2, 8),
           archive=info, grades=gr, grades_json=grades_json(home), gradelab_exit=rc3, x11_after_fresh_start=x11)
    return gr, info

def gui():
    ''' A resumed lab.  Reported, not judged: the display link of a resumed container is the subject of
        another change (the container's boot cleans /tmp after the link is made); what matters here is
        that two checkouts behave alike. '''
    ensure_running()
    stoplab()
    rc, out, secs = labtainer('-q')
    st = state()
    time.sleep(A.settle)
    x11_ok, x11 = x11_probe()
    record('gui (resume of an X11 lab, DISPLAY=%s)' % os.environ['DISPLAY'],
           {'labtainer exit 0 and "Done"': rc == 0 and 'Done.' in out,
            'every container running': all_running(st)},
           x11_display_reachable_after_resume=x11_ok, x11=x11, start_tail=tail(out, 2))

def container_nets(full):
    ''' {network: ip} of a container '''
    out = sh("docker inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{$k}}={{$v.IPAddress}} {{end}}' %s" % full)
    return dict(p.split('=', 1) for p in out.split())

def rerun():
    ''' "labtainer <lab>" on the running lab.  First take a network away from one container (as a stop
        interrupted between disconnecting and stopping leaves it) and, for the containers with X11,
        remove the link to the display: the re-run is to repair both, and restart nothing. '''
    ensure_running()
    victim = A.kill if A.kill in containers() else list(containers())[-1]
    nets_before = container_nets(containers()[victim])
    lost = sorted(nets_before)[0] if nets_before else None
    if lost:
        sh('docker network disconnect %s %s' % (lost, containers()[victim]))
    nets_cut = container_nets(containers()[victim])
    for short in x11_containers():
        sh("docker exec %s bash -c 'rm -f /tmp/.X11-unix/X*'" % containers()[short])
    x11_cut_ok, _ = x11_probe() if x11_containers() else (None, {})
    before = state()
    rc, out, secs = labtainer('-q')
    after = state()
    nets_after = container_nets(containers()[victim])
    x11_ok, x11 = x11_probe() if x11_containers() else (None, {})
    checks = {'exit 0': rc == 0,
              'says the lab is already running': 'already running' in out,
              'no ERROR lines': 'ERROR' not in out,
              'no container restarted (same id and StartedAt)': before == after and all_running(after),
              'the test did take a network away from %s' % victim: lost is not None and lost not in nets_cut,
              'the re-run reconnected it, with the same address': nets_after == nets_before}
    if x11_ok is not None:
        checks['the test did break the X display link'] = x11_cut_ok is False
        checks['the re-run restored it: each X11 container reaches the display again'] = x11_ok
    record('rerun (labtainer on a running lab)', checks, networks_before=nets_before, networks_after_disconnect=nets_cut,
           networks_after_rerun=nets_after, x11_after_rerun=x11, output=tail(out, 10)[:3])

def dead():
    victim = A.kill
    ensure_running()
    rc0, out0, _ = stoplab()                      # a complete archive to start from
    first = describe(archives()[0]) if archives() else None
    labtainer('-q')
    mark = "e2e-%d" % os.getpid()
    survivor = [c for c in containers() if c != victim][-1]
    sh("docker exec %s bash -c 'echo %s > /var/tmp/e2e-mark; echo ok'" % (containers()[survivor], mark))
    sh('docker kill %s' % containers()[victim])
    rc1, out1, _ = stoplab()
    arch = archives()
    listing = sorted(f for f in os.listdir(xfer()) if not f.startswith('.') and f != 'prev')
    part = describe(arch[0]) if arch else None
    prev_path = (arch[0] + '.previous') if arch else ''
    prev = describe(prev_path) if os.path.isfile(prev_path) else None
    rc2, out2, _ = stoplab()                      # nothing is running now
    rc3, out3, _ = labtainer('-q')
    kept = sh('docker exec %s cat /var/tmp/e2e-mark' % containers()[survivor])
    rc4, out4, _ = stoplab()
    full = describe(archives()[0]) if archives() else None
    rc5, out5, gr = gradelab()
    checks = {'stoplab with a dead container exits 1': rc1 == 1,
              'the archive was rebuilt by this stop (it is not the earlier one)': bool(part) and bool(first) and part['is_zip'] and part['sha256'] != first['sha256'],
              'no loose per-container zip left beside it': not [f for f in listing if '=' in f],
              'it holds every container but the dead one': bool(part) and member_containers(part) == sorted(v for k, v in containers().items() if k != victim),
              'the earlier complete archive is kept, byte-identical, as .previous': bool(prev) and bool(first) and prev['sha256'] == first['sha256'],
              'the student is told to restart and stop again': ('labtainer %s' % A.lab) in out1 and 'incomplete' in out1,
              'a second stoplab points at the stopped containers': 'No labs are running' in out2 and 'exist but are stopped' in out2,
              'restart exit 0, all containers running': rc3 == 0,
              'state inside a surviving container was kept across the recovery': kept == mark,
              'the final stoplab exits 0 with a complete archive': rc4 == 0 and bool(full) and member_containers(full) == sorted(containers().values())}
    record('dead (kill %s, then stoplab)' % victim, checks, stop_with_dead_container=tail(out1, 12), second_stoplab=tail(out2, 6),
           results_directory_after_that_stop=listing, earlier_archive_sha=first['sha256'] if first else None,
           partial_archive=part, previous=prev, final_archive_members=member_containers(full) if full else None, grades_after_recovery=gr)
    return gr

def nodisplay():
    ensure_running()
    stoplab()
    before = state()
    rc1, out1, _ = labtainer('-q', e=env(display=False))
    mid = state()
    rc2, out2, _ = labtainer('-r', '-q', e=env(display=False))
    after = state()
    ids = lambda st: {k: v[1] for k, v in st.items()}
    record('nodisplay (X11 lab, DISPLAY unset)',
           {'labtainer exits 1': rc1 == 1,
            'says why and what to do': 'DISPLAY' in out1 and 'graphical desktop' in out1,
            'no stack trace, no "Done"': 'Traceback' not in out1 and 'Done.' not in out1,
            'nothing started, containers untouched': ids(before) == ids(mid) and not any(v[0] == 'running' for v in mid.values()),
            'labtainer -r also exits 1 and deletes nothing': rc2 == 1 and ids(before) == ids(after)},
           exit_codes='plain start: %s, with -r: %s' % (rc1, rc2), traceback_printed='Traceback' in out1, done_printed='Done.' in out1,
           containers_before={k: v[0] for k, v in before.items()}, containers_after_plain_start={k: v[0] for k, v in mid.items()},
           containers_after_redo={k: '%s%s' % (v[0], '' if before[k][1] == v[1] else ' (was deleted%s)' % ('' if v[0] == 'absent' else ' and recreated')) for k, v in after.items()},
           output=[l for l in tail(out1, 40) if 'Traceback' in l or 'Error' in l or 'DISPLAY' in l or 'graphical' in l or 'Nothing' in l or 'Done' in l][:8],
           redo_output=[l for l in tail(out2, 40) if 'Traceback' in l or 'Error' in l or 'DISPLAY' in l or 'graphical' in l or 'Nothing' in l or 'Done' in l][:8])

def waitfor():
    waiter, peer = A.wait_for.split(':')
    cfg = os.path.join(A.labtainer_dir, 'labs', A.lab, 'config', 'start.config')
    cache = os.path.join(student_dir(), '.tmp', A.lab, 'start.config')
    ensure_running()
    stoplab()
    saved = open(cfg).read()
    try:
        lines = saved.splitlines(True)
        for i, line in enumerate(lines):
            if line.split() == ['CONTAINER', waiter]:
                lines.insert(i + 1, '\tWAIT_FOR %s\n' % peer)
                break
        open(cfg, 'w').write(''.join(lines))
        if os.path.isfile(cache):
            os.remove(cache)
        # 0: the documented use: a fresh start, the waiter's initialization follows the peer's
        def param_time(short):
            out = sh("docker exec %s stat -c '%%Y %%y' /var/labtainer/did_param" % containers()[short]).split()
            return float(out[0]) + float('0.' + out[2].split('.')[1]) if len(out) >= 3 else None
        rc0, out0, secs0 = labtainer('-r', '-q', timeout=A.hang_timeout)
        st0 = state()
        t_peer, t_waiter = (param_time(peer), param_time(waiter)) if all_running(st0) else (None, None)
        stoplab(timeout=300)
        # 1: the peer was parameterized by an earlier start, the waiter is new
        sh('docker rm -f %s' % containers()[waiter])
        rc1, out1, secs1 = labtainer('-q', timeout=A.hang_timeout)
        st1 = state()
        stoplab(timeout=300)
        # 2: the peer exists but cannot run, so it never finishes its initialization
        sh('docker rm -f %s %s' % (containers()[waiter], containers()[peer]))
        image = sh("docker images --format '{{.Repository}}' | grep -E '(^|/)%s$' | head -1" % containers()[peer])
        sh('docker create --name %s --entrypoint /bin/false %s' % (containers()[peer], image))
        rc2, out2, secs2 = labtainer('-q', timeout=A.hang_timeout)
        st2 = state()
    finally:
        open(cfg, 'w').write(saved)
        if os.path.isfile(cache):
            os.remove(cache)
        cleanup(report=False)
    hung = lambda rc, secs: 'HUNG, killed after %d s' % secs if rc is None else 'exit %s after %d s' % (rc, secs)
    record('waitfor (%s WAIT_FOR %s)' % (waiter, peer),
           {'0 fresh start: completes, every container parameterized': rc0 == 0 and all(v[0] == 'running' and v[3] for v in st0.values()),
            '0 the peer finished its initialization before the waiter finished (necessary for WAIT_FOR, not proof of it)':
                 t_peer is not None and t_waiter is not None and t_peer < t_waiter,
            '1 peer from an earlier start: the start completes (no hang)': rc1 == 0,
            '1 the waiter is running and parameterized': st1[waiter][0] == 'running' and st1[waiter][3],
            '2 peer cannot run: the start returns (no hang)': rc2 is not None,
            '2 and reports failure (exit 1, no "Done")': rc2 == 1 and 'Done.' not in out2},
           case0=hung(rc0, secs0), case0_did_param_peer_then_waiter=[t_peer, t_waiter], case1=hung(rc1, secs1), case1_tail=tail(out1, 5), case2=hung(rc2, secs2), case2_tail=tail(out2, 10))

def ctrlc():
    ''' Interrupt a first start early enough that containers are up but not parameterized.  That is a
        matter of timing, so try several delays. '''
    ensure_stopped()
    tried = []
    for delay in [float(x) for x in A.interrupt_after.split(',')]:
        rc1, out1, secs1 = labtainer('-r', '-q', interrupt_after=delay)
        time.sleep(8)
        st1 = state()
        unparam = [k for k, v in st1.items() if v[0] == 'running' and not v[3]]
        tried.append({'delay': delay, 'exit': rc1, 'state': {k: '%s%s' % (v[0], '' if v[3] or v[0] != 'running' else ', NOT parameterized') for k, v in st1.items()}})
        if unparam:
            break
    rc2, out2, _ = labtainer('-q')
    st2 = state()
    done = 'Done.' in out2
    honest = (rc2 == 0 and done and all(v[0] == 'running' and v[3] for v in st2.values())) or \
             (rc2 == 1 and not done and '"-r"' in out2)
    rc3, out3, _ = labtainer('-r', '-q')
    st3 = state()
    record('ctrlc (interrupt a first start, start again)',
           {'the interrupted start says so, without a stack trace (exit 130)': rc1 == 130 and 'interrupted' in out1 and 'Traceback' not in out1,
            'the interrupt left containers running but not parameterized (else the test proves nothing)': len(unparam) > 0,
            'starting again is honest: "Done" only if every container is parameterized, else exit 1 with the -r advice': honest,
            'labtainer -r then gives a fully parameterized lab': rc3 == 0 and all(v[0] == 'running' and v[3] for v in st3.values())},
           attempts=tried, interrupted_output=tail(out1, 6), second_start='exit %s, "Done" printed: %s' % (rc2, done),
           second_start_output=tail(out2, 8)[:5])

def cleanup(report=True):
    names = list(containers().values()) + ['%s-igrader' % A.lab]
    sh('docker rm -f %s' % ' '.join(names))
    for n in networks():
        sh('docker network rm %s %s' % (n, n.lower()))      # docker lists them in lower case
    shutil.rmtree(os.path.join(student_dir(), '.tmp', A.lab), ignore_errors=True)
    if report:
        log('\ncleanup: containers left: [%s]  networks left: [%s]' % (
            sh("docker ps -a --format '{{.Names}}' | grep -E '^%s[.-]' | tr '\\n' ' '" % re.escape(A.lab)),
            ' '.join(n for n in networks() if run('docker network inspect %s' % n.lower())[0] == 0)))

def main():
    global A
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--labtainer-dir')
    ap.add_argument('--lab')
    ap.add_argument('--scenarios', default='lifecycle,gui,rerun,dead,nodisplay,waitfor,ctrlc,home')
    ap.add_argument('--solve-cmd', default='', help='shell command that does the lab work while the lab runs')
    ap.add_argument('--expect-all-pass', action='store_true', help='every goal must grade Y after --solve-cmd')
    ap.add_argument('--kill', help='container to kill in the dead scenario')
    ap.add_argument('--wait-for', help='waiter:peer for the waitfor scenario')
    ap.add_argument('--alt-home', help='directory to use as HOME in the home scenario')
    ap.add_argument('--interrupt-after', default='2.5,4,1.5,6', help='seconds into the start at which to interrupt; several are tried')
    ap.add_argument('--hang-timeout', type=int, default=420)
    ap.add_argument('--settle', type=int, default=30)
    ap.add_argument('--evidence')
    ap.add_argument('--keep', action='store_true', help='do not remove the lab at the end')
    ap.add_argument('--compare', nargs=2, metavar='EVIDENCE', help='compare the lifecycle of two evidence files and exit')
    A = ap.parse_args()
    if A.compare:
        compare(*A.compare)
    A.labtainer_dir = os.path.abspath(A.labtainer_dir)
    if not os.environ.get('DISPLAY'):
        sys.exit('DISPLAY must name a reachable X server')
    EVID['labtainer_dir'] = A.labtainer_dir
    EVID['framework_commit'] = sh('git -C %s rev-parse --short HEAD' % A.labtainer_dir)
    EVID['framework_dirty'] = sh('git -C %s status --short -- scripts' % A.labtainer_dir)
    EVID['lab'] = A.lab
    log('framework %s @ %s %s' % (A.labtainer_dir, EVID['framework_commit'], '(modified: %s)' % EVID['framework_dirty'] if EVID['framework_dirty'] else ''))
    todo = A.scenarios.split(',')
    funcs = {'lifecycle': lifecycle, 'gui': gui, 'rerun': rerun, 'dead': dead, 'nodisplay': nodisplay, 'waitfor': waitfor, 'ctrlc': ctrlc}
    base = None
    try:
        for s in todo:
            log('\n--- running %s (%s) ---' % (s, time.strftime('%H:%M:%S')))
            try:
                if s == 'home':
                    os.makedirs(os.path.join(A.alt_home, '.local', 'share', 'labtainers'), exist_ok=True)
                    shutil.copy(os.path.join(os.environ['HOME'], '.local', 'share', 'labtainers', 'email.txt'),
                                os.path.join(A.alt_home, '.local', 'share', 'labtainers', 'email.txt'))
                    lifecycle(home=A.alt_home, name='home (HOME=%s)' % A.alt_home)
                elif s == 'lifecycle':
                    base, _ = lifecycle()
                elif s == 'dead':
                    after = dead()
                    if base is not None:
                        record('dead: grades after the recovery equal the lifecycle grades', {'identical': after == base and len(base) > 0})
                else:
                    funcs[s]()
            except Exception as e:
                import traceback
                record(s, {'scenario ran to its end': False}, exception=traceback.format_exc())
    finally:
        if not A.keep:
            cleanup()
        if A.evidence:
            with open(A.evidence, 'w') as fh:
                json.dump(EVID, fh, indent=1)
    log('\n===== summary (%s) =====' % A.labtainer_dir)
    for s in EVID['scenarios']:
        log('%-5s %s' % ('PASS' if s['pass'] else 'FAIL', s['scenario']))
    sys.exit(0 if all(s['pass'] for s in EVID['scenarios']) else 1)

if __name__ == '__main__':
    main()
