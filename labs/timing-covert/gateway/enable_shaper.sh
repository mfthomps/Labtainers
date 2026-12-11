#!/bin/bash
# Mitigation: add random delay (jitter) to traffic leaving toward the external
# network. This smears the inter-packet gaps so the receiver can no longer tell
# a short (bit 0) gap from a long (bit 1) gap -> the covert channel breaks.
OUT_IF=$(ip -o -4 addr show | awk '$4 ~ /^10\.0\.2\.1\// {print $2}')
sudo tc qdisc replace dev "$OUT_IF" root netem delay 60ms 50ms distribution normal
echo "SHAPER=on dev=$OUT_IF netem=delay_60ms_jitter_50ms"
