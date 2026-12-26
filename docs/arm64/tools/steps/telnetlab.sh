#!/bin/bash
# The telnetlab steps: telnet to the server with one wrong password, view the file, then the
# same over ssh.  Typed through a pseudo terminal into the client, as a student would.
S=telnetlab.server.student; C=telnetlab.client.student
if [ "${NO_SYSTEMD:-0}" = 1 ]; then
  docker exec $S sh -c 'pgrep rsyslogd >/dev/null || rsyslogd; pgrep xinetd >/dev/null || xinetd -stayalive -pidfile /run/xinetd.pid; mkdir -p /var/run/sshd; pgrep sshd >/dev/null || /usr/sbin/sshd'
  echo "HAND-STARTED: server: rsyslogd xinetd sshd"
fi
( sleep 5; echo 'telnet 172.20.0.3'; sleep 8; echo ubuntu; sleep 4; echo wrongpw; sleep 8; echo ubuntu; sleep 4; echo ubuntu; sleep 8
  echo 'cat filetoview.txt'; sleep 4; echo exit; sleep 5
  echo 'ssh -o StrictHostKeyChecking=no ubuntu@172.20.0.3'; sleep 10; echo ubuntu; sleep 8; echo 'cat filetoview.txt'; sleep 4; echo exit; sleep 4; echo exit ) \
  | script -qfc "docker exec -it $C bash -l" /dev/null | tail -40
