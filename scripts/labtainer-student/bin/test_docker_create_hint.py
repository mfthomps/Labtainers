#!/opt/labtainer/venv/bin/python3
'''
Tests of how a failed "docker create" is reported at lab start, see
docker_create_hint, ReportCreateFailure and DoStart in labutils.py.
No Docker is needed; the Docker messages below were captured from real runs.

Run from this directory:
    ./test_docker_create_hint.py
'''
import io
import os
import sys
import unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import labutils

''' docker 26.1.4 client, docker 24.0.9 daemon:
    docker create --network <net> --mac-address <mac> <image> '''
MAC_ERR = '"specify mac-address per network" requires API version 1.44, but the Docker daemon API version is 1.43\n'
NO_DAEMON_ERR = 'Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?\n'
OTHER_API_ERR = '"some later option" requires API version 1.99, but the Docker daemon API version is 1.52\n'
UNRELATED_ERR = 'Error response from daemon: Conflict. The container name "/x.y.student" is already in use\n'

class FakeLogger():
    def debug(self, s):
        pass
    def warning(self, s):
        pass
    def error(self, s):
        pass

class TestDockerCreateHint(unittest.TestCase):
    def test_mac_per_network(self):
        hint = labutils.docker_create_hint(MAC_ERR)
        self.assertTrue(hint)
        self.assertIn('1.44', hint)
        self.assertIn('Docker 25.0', hint)
        self.assertIn('daemon', hint)
        self.assertIn('Upgrade', hint)
        self.assertIn('client is not enough', hint)

    def test_other_api_version(self):
        hint = labutils.docker_create_hint(OTHER_API_ERR)
        self.assertTrue(hint)
        self.assertIn('daemon', hint)
        self.assertIn('Upgrade', hint)
        ''' do not claim a version that the message did not name '''
        self.assertNotIn('1.44', hint)

    def test_no_daemon(self):
        hint = labutils.docker_create_hint(NO_DAEMON_ERR)
        self.assertIn('Docker seems not to be running', hint)
        self.assertIn('sudo systemctl restart docker', hint)

    def test_unrelated(self):
        self.assertIsNone(labutils.docker_create_hint(UNRELATED_ERR))
        self.assertIsNone(labutils.docker_create_hint(''))
        self.assertIsNone(labutils.docker_create_hint(None))

class TestReportCreateFailure(unittest.TestCase):
    def setUp(self):
        labutils.create_hints_shown.clear()
        self.saved = sys.stdout
        sys.stdout = io.StringIO()

    def tearDown(self):
        sys.stdout = self.saved

    def test_shows_docker_message_and_hint_once(self):
        labutils.ReportCreateFailure('arp-spoof.attacker.student', MAC_ERR)
        labutils.ReportCreateFailure('arp-spoof.user.student', MAC_ERR)
        out = sys.stdout.getvalue()
        self.assertIn('ERROR: could not create container arp-spoof.attacker.student', out)
        self.assertIn('ERROR: could not create container arp-spoof.user.student', out)
        self.assertEqual(out.count(MAC_ERR.strip()), 2)
        self.assertEqual(out.count('too old for this lab'), 1)
        ''' the progress line rewrites the line above the cursor, leave it a blank one '''
        self.assertTrue(out.endswith('\n\n'))

    def test_unknown_failure_still_shown(self):
        labutils.ReportCreateFailure('x.y.student', UNRELATED_ERR)
        out = sys.stdout.getvalue()
        self.assertIn('ERROR: could not create container x.y.student', out)
        self.assertIn(UNRELATED_ERR.strip(), out)

class FakeStartConfig():
    def __init__(self, names):
        self.containers = {}
        for name in names:
            self.containers[name] = name

class TestDoStartReport(unittest.TestCase):
    ''' Run DoStart with its helpers replaced, so that no Docker is needed.
        DoStartOne is replaced by one that fails for the named containers. '''
    def runDoStart(self, names, fail):
        self.stopped = []
        def fakeDoStartOne(labname, name, container, start_config, labtainer_config, lab_path,
                           student_email, quiet_start, results, auto_grade, image_info):
            if name in fail:
                labutils.ReportCreateFailure('%s.%s.student' % (labname, name), MAC_ERR)
                results.append(False)
                return
            results.append(True)
        def fakeDoStop(*args, **kwargs):
            self.stopped.append(args)
        class Stop(Exception):
            ''' leave DoStart once past the code under test '''
            pass
        def fakeReadFirst(*args, **kwargs):
            raise Stop()
        saved = {}
        fakes = {'logger': FakeLogger(), 'SetXhost': lambda: None,
                 'CheckLabContainerApps': lambda a, b, c: True,
                 'CreateSubnets': lambda a: False, 'ClearStartSync': lambda: None,
                 'CheckEmailReloadStartConfig': lambda sc, *args: (sc, 'me@example.com'),
                 'SkipContainer': lambda *args: False,
                 'DoStartOne': fakeDoStartOne, 'DoStop': fakeDoStop, 'readFirst': fakeReadFirst}
        for item in fakes:
            saved[item] = getattr(labutils, item, None)
            setattr(labutils, item, fakes[item])
        saved_out, saved_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
        code = None
        try:
            labutils.DoStart(FakeStartConfig(names), None, '/tmp/no-such-dir/lt120lab', True, None, None, None)
        except Stop:
            pass
        except SystemExit as e:
            code = e.code
        finally:
            out, err = sys.stdout.getvalue(), sys.stderr.getvalue()
            sys.stdout, sys.stderr = saved_out, saved_err
            for item in saved:
                setattr(labutils, item, saved[item])
        return code, out, err

    def test_all_start(self):
        code, out, err = self.runDoStart(['a', 'b', 'c'], [])
        self.assertIsNone(code)
        self.assertEqual(len(self.stopped), 0)
        self.assertEqual(err, '')
        ''' the output of a good start is what it was before '''
        self.assertEqual(out, 'Starting the lab, this may take a moment...\n'
                              'Started 3 containers, 0 completed initialization, please wait...\n'
                              '\033[1F\033[2K'
                              'Started 3 containers, 3 completed initialization. Done.\n')

    def test_one_fails(self):
        code, out, err = self.runDoStart(['a', 'b', 'c'], ['b'])
        self.assertEqual(code, 1)
        self.assertEqual(len(self.stopped), 1)
        self.assertNotIn('Done.', out)
        self.assertTrue(out.endswith('\033[1F\033[2KStarted 3 containers, 2 completed initialization, 1 failed.\n'))
        self.assertIn('ERROR: could not create container lt120lab.b.student', out)
        self.assertIn(MAC_ERR.strip(), out)
        self.assertIn('too old for this lab', out)
        self.assertIn('ERROR: the lab did not start, 1 of 3 containers failed.', err)

    def test_all_fail(self):
        code, out, err = self.runDoStart(['a', 'b'], ['a', 'b'])
        self.assertEqual(code, 1)
        self.assertEqual(len(self.stopped), 1)
        self.assertTrue(out.endswith('Started 2 containers, 0 completed initialization, 2 failed.\n'))
        self.assertEqual(out.count('too old for this lab'), 1)
        self.assertIn('ERROR: the lab did not start, 2 of 2 containers failed.', err)

if __name__ == '__main__':
    unittest.main()
