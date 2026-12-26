#!/bin/bash
# The pubkey steps that are graded: visit sites in the lab's Firefox (needs Internet access).
# The lab starts Firefox itself; that instance is closed and one is started on the three sites,
# then closed so that the history is written.
C=pubkey.pubkey.student
ffx(){ docker exec -u ubuntu $C sh -c 'pkill firefox; for n in 1 2 3 4 5 6 7 8 9 10; do pgrep firefox >/dev/null || exit 0; sleep 2; done; pkill -9 firefox; sleep 2'; }
ffx
docker exec -d -u ubuntu -w /home/ubuntu -e DISPLAY="$DISPLAY" -e HOME=/home/ubuntu $C sh -c 'firefox https://www.usc.edu https://www.dav.org https://www.yahoo.com > /tmp/firefox-steps.log 2>&1'
sleep ${FIREFOX_WAIT:-90}
ffx
docker exec $C sh -c 'tail -3 /tmp/firefox-steps.log; ls -la /home/ubuntu/.mozilla/firefox/*default*/places.sqlite*'
