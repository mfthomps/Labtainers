#!/opt/labtainer/venv/bin/python3
'''
Unit tests for the student-facing stability fixes in the start/stop scripts.
They need neither Docker nor a network: a fake "docker" command and stub objects
stand in for the containers, so that failures (a dead container, a full disk, a
failed pull, no X display) can be injected.

Run from anywhere:
    testsets/unit/test_student_stability.py
Set LABTAINER_TEST_BIN to the scripts/labtainer-student/bin of another checkout to
run the same tests against it (e.g., to see which ones fail without the fixes).
'''
import errno
import importlib.util
import io
import os
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.getenv('LABTAINER_TEST_BIN', os.path.join(HERE, '..', '..', 'scripts', 'labtainer-student', 'bin'))
BIN = os.path.abspath(BIN)
STUDENT_DIR = os.path.dirname(BIN)
sys.path.insert(0, BIN)
sys.path.insert(0, os.path.join(STUDENT_DIR, 'lab_bin'))
sys.dont_write_bytecode = True
os.environ.setdefault('LABTAINER_DIR', os.path.dirname(os.path.dirname(STUDENT_DIR)))
os.chdir(STUDENT_DIR)
import labutils
import dockerPull

class StubLogger():
    def __init__(self):
        self.lines = []
    def debug(self, m): self.lines.append(('debug', str(m)))
    def info(self, m): self.lines.append(('info', str(m)))
    def warning(self, m): self.lines.append(('warning', str(m)))
    def error(self, m): self.lines.append(('error', str(m)))
    def errors(self):
        return '\n'.join(m for l, m in self.lines if l == 'error')

class Obj():
    def __init__(self, **kw):
        self.__dict__.update(kw)

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='lt-stab-')
        self.saved_env = dict(os.environ)
        self.saved_cwd = os.getcwd()
        self.saved = {}
        self.home = os.path.join(self.tmp, 'home dir'.replace(' ', '_'))
        os.makedirs(self.home)
        os.environ['HOME'] = self.home
        self.work = os.path.join(self.tmp, 'work')
        os.makedirs(self.work)
        os.chdir(self.work)
        labutils.logger = StubLogger()
        if hasattr(labutils, 'start_notes'):
            del labutils.start_notes[:]
        self.config = Obj(host_home_xfer='labtainer_xfer/')
        self.start_config = Obj(collect_docs='no', labname='mylab', subnets={}, containers={})
        self.xfer = os.path.join(self.home, 'labtainer_xfer', 'mylab')
        if not hasattr(labutils, 'HostXferDir'):
            ''' A tree that builds result paths as /home/<user>/...: point those at the test's home, not the real one. '''
            self.patch(labutils.getpass, 'getuser', lambda: os.path.relpath(self.home, '/home'))

    def tearDown(self):
        for (mod, name), value in self.saved.items():
            setattr(mod, name, value)
        os.chdir(self.saved_cwd)
        os.environ.clear()
        os.environ.update(self.saved_env)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def patch(self, mod, name, value):
        if (mod, name) not in self.saved:
            self.saved[(mod, name)] = getattr(mod, name)
        setattr(mod, name, value)

    def fakeDocker(self, script):
        ''' put a "docker" shell script, with the given body, first on PATH '''
        bindir = os.path.join(self.tmp, 'fakebin')
        os.makedirs(bindir, exist_ok=True)
        path = os.path.join(bindir, 'docker')
        with open(path, 'w') as fh:
            fh.write('#!/bin/sh\n' + script + '\n')
        os.chmod(path, 0o755)
        os.environ['PATH'] = bindir + os.pathsep + os.environ['PATH']
        return os.path.join(self.tmp, 'docker.calls')

    def makeZip(self, container, content='work'):
        os.makedirs(self.xfer, exist_ok=True)
        path = os.path.join(self.xfer, 'me_at_x.mylab=mylab.%s.student.zip' % container)
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('result.txt', content)
        return path

    def labPath(self):
        return os.path.join(self.xfer, 'me_at_x.mylab.lab')

    def makeOldLab(self):
        os.makedirs(self.xfer, exist_ok=True)
        with open(self.labPath(), 'w') as fh:
            fh.write('EARLIER ARCHIVE')

class TestGatherZips(Base):
    def gather(self, zips, **kw):
        return labutils.GatherZips(zips, self.config, self.start_config, 'mylab', os.path.join(self.tmp, 'nolab'), **kw)

    def test_archive_built_and_zips_removed(self):
        zips = [self.makeZip('a'), self.makeZip('b')]
        self.gather(list(zips))
        with zipfile.ZipFile(self.labPath()) as z:
            names = z.namelist()
        for zname in zips:
            self.assertIn(os.path.basename(zname), names)
            self.assertFalse(os.path.exists(zname))
        self.assertEqual(os.getcwd(), self.work)
        self.assertEqual([f for f in os.listdir(self.xfer) if f.endswith('.tmp')], [])

    def test_failure_keeps_earlier_archive_and_zips(self):
        ''' a full disk while the archive is written must not destroy the earlier archive '''
        self.makeOldLab()
        zips = [self.makeZip('a'), self.makeZip('b')]
        real_write = zipfile.ZipFile.write
        def failing_write(zself, filename, *args, **kwargs):
            if str(filename).endswith('b.student.zip'):
                raise OSError(errno.ENOSPC, 'No space left on device')
            return real_write(zself, filename, *args, **kwargs)
        self.patch(zipfile.ZipFile, 'write', failing_write)
        try:
            retval = self.gather(list(zips))
        except OSError:
            retval = 'raised'
        with open(self.labPath()) as fh:
            self.assertEqual(fh.read(), 'EARLIER ARCHIVE', 'the earlier archive was destroyed')
        for zname in zips:
            self.assertTrue(os.path.exists(zname), 'per-container zip was removed though the archive failed')
        self.assertIsNone(retval)
        self.assertIn('disk is full', labutils.logger.errors())
        self.assertEqual([f for f in os.listdir(self.xfer) if f.endswith('.tmp')], [])
        self.assertEqual(os.getcwd(), self.work)

    def test_archive_replaced_where_rename_cannot_replace(self):
        ''' e.g., a results directory on a shared folder whose rename does not replace an existing file '''
        self.makeOldLab()
        def no_replace(src, dst):
            raise OSError(errno.EPERM, 'Operation not permitted')
        self.patch(os, 'replace', no_replace)
        self.gather([self.makeZip('a')])
        self.assertTrue(zipfile.is_zipfile(self.labPath()))
        self.assertEqual([f for f in os.listdir(self.xfer) if f.endswith('.tmp')], [])

    def test_partial_keeps_previous(self):
        self.makeOldLab()
        self.gather([self.makeZip('a')], partial=True)
        with open(self.labPath() + '.previous') as fh:
            self.assertEqual(fh.read(), 'EARLIER ARCHIVE')
        self.assertTrue(zipfile.is_zipfile(self.labPath()))

    def test_home_not_under_slash_home(self):
        ''' results go beneath $HOME, wherever that is '''
        self.gather([self.makeZip('a')])
        self.assertTrue(os.path.isfile(self.labPath()))
        self.assertEqual(labutils.HostXferDir(self.config, 'mylab'), self.xfer)

class TestDoStop(Base):
    def test_dead_container_does_not_discard_the_rest(self):
        ''' one container not running: the others' work must still reach the archive '''
        self.makeOldLab()
        self.start_config.containers = {'a': Obj(name='a', full_name='mylab.a.student'),
                                        'b': Obj(name='b', full_name='mylab.b.student')}
        def fakeStopOne(start_config, labtainer_config, lab_path, name, container, zip_file_list, ignore_stop_error, results, keep_running):
            if name == 'a':
                zip_file_list.append(self.makeZip('a', 'work of a'))
                results.append(True)
            else:
                labutils.logger.error('container %s not running' % container.full_name)
                results.append(False)
        self.patch(labutils, 'DoStopOne', fakeStopOne)
        self.patch(labutils, 'SynchStop', lambda *a, **k: None)
        self.patch(labutils, 'RemoveSubnets', lambda *a, **k: None)
        out = io.StringIO()
        with self.assertRaises(SystemExit) as cm:
            with redirect_stdout(out):
                labutils.DoStop(self.start_config, self.config, os.path.join(self.tmp, 'mylab'), False)
        self.assertEqual(cm.exception.code, 1)
        self.assertTrue(zipfile.is_zipfile(self.labPath()), 'no archive was built from the containers that were running')
        with zipfile.ZipFile(self.labPath()) as z:
            self.assertIn('me_at_x.mylab=mylab.a.student.zip', z.namelist())
        with open(self.labPath() + '.previous') as fh:
            self.assertEqual(fh.read(), 'EARLIER ARCHIVE')
        self.assertIn('labtainer mylab', out.getvalue())

    def test_incomplete_cleanup_stop_keeps_earlier_archive(self):
        ''' the stop that follows a failed start (errors ignored) must not replace a complete archive with a partial one '''
        self.makeOldLab()
        self.start_config.containers = {'a': Obj(name='a', full_name='mylab.a.student'),
                                        'b': Obj(name='b', full_name='mylab.b.student')}
        def fakeStopOne(start_config, labtainer_config, lab_path, name, container, zip_file_list, ignore_stop_error, results, keep_running):
            if name == 'a':
                zip_file_list.append(self.makeZip('a', 'work of a'))
                results.append(True)
            else:
                results.append(False)
        self.patch(labutils, 'DoStopOne', fakeStopOne)
        self.patch(labutils, 'SynchStop', lambda *a, **k: None)
        self.patch(labutils, 'RemoveSubnets', lambda *a, **k: None)
        labutils.DoStop(self.start_config, self.config, os.path.join(self.tmp, 'mylab'), True)
        with open(self.labPath() + '.previous') as fh:
            self.assertEqual(fh.read(), 'EARLIER ARCHIVE')

    def test_normal_stop(self):
        self.start_config.containers = {'a': Obj(name='a', full_name='mylab.a.student')}
        def fakeStopOne(start_config, labtainer_config, lab_path, name, container, zip_file_list, ignore_stop_error, results, keep_running):
            zip_file_list.append(self.makeZip('a'))
            results.append(True)
        self.patch(labutils, 'DoStopOne', fakeStopOne)
        self.patch(labutils, 'SynchStop', lambda *a, **k: None)
        self.patch(labutils, 'RemoveSubnets', lambda *a, **k: None)
        self.assertTrue(labutils.DoStop(self.start_config, self.config, os.path.join(self.tmp, 'mylab'), False))
        self.assertTrue(zipfile.is_zipfile(self.labPath()))
        self.assertFalse(os.path.exists(self.labPath() + '.previous'))

    def test_stop_whose_archive_cannot_be_written_is_not_a_success(self):
        self.makeOldLab()
        self.start_config.containers = {'a': Obj(name='a', full_name='mylab.a.student')}
        def fakeStopOne(start_config, labtainer_config, lab_path, name, container, zip_file_list, ignore_stop_error, results, keep_running):
            zip_file_list.append(self.makeZip('a'))
            results.append(True)
        def failing_write(zself, filename, *args, **kwargs):
            raise OSError(errno.ENOSPC, 'No space left on device')
        self.patch(labutils, 'DoStopOne', fakeStopOne)
        self.patch(labutils, 'SynchStop', lambda *a, **k: None)
        self.patch(labutils, 'RemoveSubnets', lambda *a, **k: None)
        self.patch(zipfile.ZipFile, 'write', failing_write)
        out = io.StringIO()
        with self.assertRaises(SystemExit) as cm:
            with redirect_stdout(out):
                labutils.DoStop(self.start_config, self.config, os.path.join(self.tmp, 'mylab'), False)
        self.assertEqual(cm.exception.code, 1)
        with open(self.labPath()) as fh:
            self.assertEqual(fh.read(), 'EARLIER ARCHIVE')
        self.assertIn('labtainer mylab', out.getvalue())

class TestWaitStartSync(Base):
    def setUp(self):
        Base.setUp(self)
        os.environ['USER'] = 'lt-stab-%d' % os.getpid()
        labutils.ClearStartSync()
    def tearDown(self):
        shutil.rmtree(os.path.dirname(labutils.GetStartSyncDir()), ignore_errors=True)
        Base.tearDown(self)

    def waitInThread(self, *args):
        ''' run WaitStartSync, give it 4 seconds; return its value or 'HUNG' '''
        box = []
        t = threading.Thread(target=lambda: box.append(labutils.WaitStartSync(*args)))
        t.daemon = True
        t.start()
        t.join(4)
        if t.is_alive():
            ''' let the thread go '''
            labutils.CreateStartSync(args[0])
            t.join(3)
            return 'HUNG'
        return box[0]

    def launched(self):
        if hasattr(labutils, 'start_threads_launched'):
            labutils.start_threads_launched.set()

    def test_waited_for_container_failed(self):
        ''' the container waited for never finishes: fail, do not wait forever '''
        self.launched()
        self.patch(labutils, 'DockerCmd', lambda *a, **k: False)
        self.assertIs(self.waitInThread('server', 'mylab'), False)

    def test_waited_for_container_from_earlier_start(self):
        ''' the container waited for was parameterized by an earlier start: go on '''
        self.launched()
        self.patch(labutils, 'DockerCmd', lambda *a, **k: True)
        self.assertIs(self.waitInThread('server', 'mylab'), True)

    def test_waits_while_thread_runs(self):
        self.launched()
        self.patch(labutils, 'DockerCmd', lambda *a, **k: False)
        def slow():
            time.sleep(1.5)
            labutils.CreateStartSync('server')
        t = threading.Thread(target=slow, name='server')
        t.start()
        self.assertIs(self.waitInThread('server', 'mylab'), True)
        t.join()

class FakeApi():
    def __init__(self, lines=None, raises=None):
        self.lines = lines
        self.raises = raises
    def pull(self, name, stream=True, decode=True):
        if self.raises is not None:
            raise self.raises
        return iter(self.lines)

class TestDockerPull(Base):
    def pull(self, **kw):
        self.patch(dockerPull.docker, 'from_env', lambda: Obj(api=FakeApi(**kw)))
        out = io.StringIO()
        with redirect_stdout(out):
            retval = dockerPull.pull('labtainers/nolab.x.student')
        return retval, out.getvalue()

    def test_good_pull(self):
        ok, out = self.pull(lines=[{'status': 'Pulling from x', 'id': 'latest'}, {'status': 'Pulling fs layer', 'id': 'aa'},
                                   {'status': 'Pull complete', 'id': 'aa'}, {'status': 'Digest: sha256:00'}, 
                                   {'status': 'Status: Downloaded newer image'}])
        self.assertTrue(ok)
        self.assertIn('Status: Downloaded', out)

    def test_disk_full_part_way(self):
        ''' an error line in the stream is a failed pull, not a success '''
        ok, out = self.pull(lines=[{'status': 'Pulling fs layer', 'id': 'aa'},
              {'errorDetail': {'message': 'x'}, 'error': 'failed to register layer: write /usr/lib/x: no space left on device'}])
        self.assertFalse(ok)
        self.assertIn('disk is full', out)

    def test_rate_limit(self):
        ok, out = self.pull(raises=Exception('500 Server Error: toomanyrequests: You have reached your pull rate limit.'))
        self.assertFalse(ok)
        self.assertIn('limit', out)
        self.assertIn('Wait', out)

    def test_connection_lost_part_way(self):
        def gen():
            yield {'status': 'Pulling fs layer', 'id': 'aa'}
            raise IOError('Connection reset by peer')
        ok, out = self.pull(lines=gen())
        self.assertFalse(ok)
        self.assertIn('network', out)

class TestNoDisplay(Base):
    def test_display_num(self):
        if not hasattr(labutils, 'GetDisplayNum'):
            self.fail('no GetDisplayNum')
        for value, expect in ((':0', 0), (':1.0', 1), ('localhost:10.0', 10), ('', None), ('wayland-0', None), (':x', None)):
            os.environ['DISPLAY'] = value
            self.assertEqual(labutils.GetDisplayNum(), expect, value)
        del os.environ['DISPLAY']
        self.assertIsNone(labutils.GetDisplayNum())

    def test_xhost_missing_or_no_display(self):
        os.environ.pop('DISPLAY', None)
        labutils.SetXhost()
        os.environ['DISPLAY'] = ':77'
        os.environ['PATH'] = os.path.join(self.tmp, 'empty')
        labutils.SetXhost()

    def test_parameterize_without_display(self):
        ''' DISPLAY unset must not crash the container's start thread '''
        os.environ.pop('DISPLAY', None)
        self.fakeDocker('exit 0')
        self.patch(labutils, 'CopyLabBin', lambda *a, **k: None)
        self.patch(labutils, 'DockerCmd', lambda *a, **k: True)
        self.assertTrue(labutils.ParameterizeMyContainer('mylab.a.student', 'mylab.a.student', 'ubuntu', '', 'seed',
                        'me@x', 'mylab', '/nolab', 'a', None))

    def test_gui_container_without_display_fails_the_start(self):
        os.environ.pop('DISPLAY', None)
        container = Obj(name='a', full_name='mylab.a.student', image_name='mylab.a.student', user='ubuntu', password='', x11='yes')
        self.patch(labutils, 'AllContainersCreated', lambda c: True)
        results = []
        labutils.DoStartOne('mylab', 'a', container, self.start_config, self.config, '/nolab', 'me@x', True, results, False, None)
        self.assertEqual(results, [False])

class TestAlreadyRunning(Base):
    def test_rerun_leaves_running_container(self):
        ''' "labtainer <lab>" on a lab that is running: no error, nothing restarted '''
        os.environ['DISPLAY'] = ':0'
        container = Obj(name='a', full_name='mylab.a.student', image_name='mylab.a.student', user='ubuntu', password='', 
                        x11='no', container_nets={}, did_nets=[], clone_copies=None, clone=1, hostname='a', no_param=False,
                        no_gw=False, no_resolve=False, tap='no', lab_gateway=None, name_server=None)
        self.start_config.containers = {'a': container}
        started = []
        self.patch(labutils, 'AllContainersCreated', lambda c: True)
        self.patch(labutils, 'IsContainerRunning', lambda n: True)
        self.patch(labutils, 'DoCmd', lambda cmd: started.append(cmd) or True)
        self.patch(labutils, 'DockerCmd', lambda *a, **k: True)
        results = []
        out = io.StringIO()
        with redirect_stdout(out):
            labutils.DoStartOne('mylab', 'a', container, self.start_config, self.config, '/nolab', 'me@x', True, results, False, None)
        self.assertEqual(results, [True])
        self.assertEqual(started, [])
        self.assertIn('already running', ' '.join(labutils.start_notes))
        self.assertEqual(labutils.logger.errors(), '')

    def test_rerun_reconnects_networks_and_display_link(self):
        ''' a running container may have lost its networks (interrupted stop) or its X display link '''
        os.environ['DISPLAY'] = ':7'
        container = Obj(name='a', full_name='mylab.a.student', image_name='mylab.a.student', user='ubuntu', password='', 
                        x11='YES', container_nets={'NET1': '10.0.0.2', 'NET2': '10.0.1.2'}, did_nets=[], clone_copies=None, clone=1, 
                        hostname='a', no_param=False, no_gw=False, no_resolve=False, tap='no', lab_gateway=None, name_server=None)
        self.start_config.containers = {'a': container}
        self.start_config.subnets = {'NET1': Obj(tap=False), 'NET2': Obj(tap=False)}
        connected, started, docker_cmds = [], [], []
        self.patch(labutils, 'AllContainersCreated', lambda c: True)
        self.patch(labutils, 'IsContainerRunning', lambda n: True)
        self.patch(labutils, 'IsParameterized', lambda n: True)
        self.patch(labutils, 'ConnectNetworkToContainer', lambda sc, name, net, ip: connected.append((name, net, ip)) or 0)
        self.patch(labutils, 'DoCmd', lambda cmd: started.append(cmd) or True)
        self.patch(labutils, 'DockerCmd', lambda cmd, *a, **k: docker_cmds.append(cmd) or True)
        results = []
        labutils.DoStartOne('mylab', 'a', container, self.start_config, self.config, '/nolab', 'me@x', True, results, False, None)
        self.assertEqual(results, [True])
        self.assertEqual(sorted(connected), [('mylab.a.student', 'NET1', '10.0.0.2'), ('mylab.a.student', 'NET2', '10.0.1.2')])
        self.assertEqual(started, [], 'a running container must not be started again')
        self.assertEqual(len(docker_cmds), 1)
        self.assertIn('ln -fs /var/tmp/.X11-unix/X7 /tmp/.X11-unix/X7', docker_cmds[0])
        self.assertEqual(labutils.logger.errors(), '')

    def test_running_but_not_parameterized_is_not_done(self):
        ''' a first start that was interrupted left the container running, not parameterized '''
        os.environ['DISPLAY'] = ':0'
        container = Obj(name='a', full_name='mylab.a.student', image_name='mylab.a.student', user='ubuntu', password='', 
                        x11='no', container_nets={}, did_nets=[], clone_copies=None, clone=1, hostname='a', no_param=False,
                        no_gw=False, no_resolve=False, tap='no', lab_gateway=None, name_server=None)
        self.start_config.containers = {'a': container}
        stopped = []
        self.patch(labutils, 'AllContainersCreated', lambda c: True)
        self.patch(labutils, 'IsContainerRunning', lambda n: True)
        self.patch(labutils, 'DockerCmd', lambda cmd, *a, **k: 'did_param' not in cmd)
        self.patch(labutils, 'DoStop', lambda *a, **k: stopped.append(True))
        results = []
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                labutils.DoStartOne('mylab', 'a', container, self.start_config, self.config, '/nolab', 'me@x', True, results, False, None)
            except SystemExit:
                pass
        self.assertEqual(results, [False])
        self.assertEqual(stopped, [], 'the start thread must not stop the lab itself')
        self.assertIn('"-r"', ' '.join(labutils.start_notes))

class TestStopAdvice(Base):
    def loadStop(self):
        spec = importlib.util.spec_from_file_location('lt_stop', os.path.join(BIN, 'stop.py'))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_stopped_containers_named(self):
        stop = self.loadStop()
        self.assertEqual(stop.stoppedLabs(['mylab.a.student', 'mylab.b.student', 'other', 'lab2.x.student', 'mylab-igrader']), ['mylab', 'lab2'])
        self.fakeDocker('echo mylab.a.student; echo lab2.x.student')
        out = io.StringIO()
        with redirect_stdout(out):
            stop.stoppedLabAdvice('all', 'mylab')
        self.assertIn('labtainer mylab', out.getvalue())
        self.assertNotIn('lab2', out.getvalue())

class TestStudentArgs(Base):
    def test_keep_running_false_is_false(self):
        ''' Student.py False must mean: do not keep running '''
        spec = importlib.util.spec_from_file_location('lt_student', os.path.join(STUDENT_DIR, 'lab_bin', 'Student.py'))
        student = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(student)
        seen = []
        class Done(Exception):
            pass
        def fakeKill(homeLocal, keep_running, logger):
            seen.append(keep_running)
            raise Done()
        student.killMonitoredProcess = fakeKill
        import logging
        self.patch(logging, 'FileHandler', lambda path: logging.NullHandler())
        saved = sys.argv
        for value, expect in (('False', False), ('True', True)):
            sys.argv = ['Student.py', 'ubuntu', 'mylab.a.student', value]
            try:
                student.main()
            except Done:
                pass
            finally:
                sys.argv = saved
        self.assertEqual(seen, [False, True])

if __name__ == '__main__':
    unittest.main(verbosity=2)
