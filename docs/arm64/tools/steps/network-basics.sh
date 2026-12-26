#!/bin/bash
# The network-basics steps that are graded: tcpdump on box1 while box2 pings it and logs in
# over ssh, then the ARP table on box2.  Typed through pseudo terminals, as a student would.
pty(){ script -qfc "docker exec -it $1 bash -l" /dev/null; }
( sleep 4; echo 'sudo tcpdump -vv -n -e -i eth0'; sleep 50; printf '\003'; sleep 4; echo exit ) | pty network-basics.box1.student | tail -15 &
sleep 10
( sleep 4; echo 'arp -a'; sleep 3; echo 'ping -c 2 172.0.0.2'; sleep 6
  echo 'ssh -o StrictHostKeyChecking=no ubuntu@172.0.0.2'; sleep 8; echo ubuntu; sleep 6; echo exit; sleep 4
  echo 'arp -a'; sleep 4; echo exit ) | pty network-basics.box2.student | tail -25
wait
