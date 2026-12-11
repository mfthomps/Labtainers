#!/bin/bash
# Capture the mirrored carrier traffic (TEE'd to the monitor by the gateway) for
# a window, then run the statistical detector. Start this first, then run the
# covert send and the benign traffic so both flows fall inside the window.
cd "$HOME"
MON_IF=$(ip -o -4 addr show | awk '$4 ~ /^10\.0\.3\.2\// {print $2}')
W=${1:-60}
echo "[monitor] capturing mirrored traffic on $MON_IF for ${W}s..."
sudo timeout "$W" tcpdump -i "$MON_IF" -tt -n -w /tmp/mon.pcap \
    'udp and (src host 10.0.1.10 or src host 10.0.1.20)' 2>/dev/null
echo "[monitor] running detector..."
python3 detector.py /tmp/mon.pcap
