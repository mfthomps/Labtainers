#!/usr/bin/env python3
"""
dlp_scan.py -- gateway content-inspection (DLP) engine.

Reads a capture of the carrier traffic and scans every payload for the sensitive
secret value. Because the covert channel encodes the secret in packet TIMING and
never in a payload, a content-only inspector finds zero occurrences -- which is
exactly the point: timing channels defeat payload inspection.

Stdlib only; uses tcpdump to read the pcap.
"""
import sys
import re
import subprocess
import dlp_config as cfg


def run(args):
    return subprocess.run(args, capture_output=True, text=True).stdout


def main():
    pcap = sys.argv[1] if len(sys.argv) > 1 else "/tmp/dlp.pcap"
    flt = ["udp", "port", str(cfg.CARRIER_PORT)]

    # Count inspected carrier packets.
    plain = run(["tcpdump", "-r", pcap, "-n", "-tt"] + flt)
    n_pkts = sum(1 for ln in plain.splitlines() if " UDP," in ln or " UDP " in ln)

    # Inspect ONLY the payload dump for the secret value. tcpdump's per-packet
    # summary line ("HH:MM:SS.ffffff IP src.port > dst.port: UDP, length N")
    # prints ports and lengths in decimal, which could coincidentally contain the
    # secret's digits and cause a FALSE DLP hit. We drop those summary lines and
    # scan only the ASCII payload-dump lines (the actual packet bytes).
    raw = run(["tcpdump", "-r", pcap, "-A", "-n"] + flt)
    summary = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d+\s+IP\b")
    payload = "\n".join(ln for ln in raw.splitlines() if not summary.match(ln))
    hits = len(re.findall(re.escape(str(cfg.SECRET)), payload))

    print("DLP_PACKETS_SCANNED=%d" % n_pkts)
    print("DLP_SECRET_HITS=%d" % hits)


if __name__ == "__main__":
    main()
