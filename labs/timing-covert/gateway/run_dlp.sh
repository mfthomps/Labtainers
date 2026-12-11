#!/bin/bash
# Gateway DLP: capture the carrier traffic on the inside interface for a window,
# then scan payloads for the secret. Run this during the covert send.
cd "$HOME"
IN_IF=$(ip -o -4 addr show | awk '$4 ~ /^10\.0\.1\.1\// {print $2}')
PORT=$(python3 -c "import dlp_config; print(dlp_config.CARRIER_PORT)")
W=${1:-60}
echo "[gateway] DLP capturing payloads on $IN_IF (udp port $PORT) for ${W}s..."
sudo timeout "$W" tcpdump -i "$IN_IF" -n -w /tmp/dlp.pcap "udp port $PORT" 2>/dev/null
echo "[gateway] scanning captured payloads for the secret..."
python3 dlp_scan.py /tmp/dlp.pcap
