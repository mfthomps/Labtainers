#!/bin/bash
# Turn the traffic-shaping mitigation off again (restore normal forwarding).
OUT_IF=$(ip -o -4 addr show | awk '$4 ~ /^10\.0\.2\.1\// {print $2}')
sudo tc qdisc del dev "$OUT_IF" root 2>/dev/null
echo "SHAPER=off dev=$OUT_IF"
