#!/usr/bin/env python3
"""
detector.py -- statistical timing-covert-channel detector (defender side).

Reads a tcpdump capture of the mirrored carrier traffic and, for each source
flow, measures the inter-packet delays and computes the normalized Shannon
entropy of their histogram:

  * a covert flow uses only two tight gap values (bimodal) -> LOW entropy
  * benign traffic is spread over a continuous range        -> HIGH entropy

A flow is flagged covert when its normalized entropy falls below a threshold.
The threshold is a tunable design parameter (sweep it for the ROC curve in the
experimental evaluation). Stdlib only; tcpdump reads the pcap.

Prints per-flow lines plus COVERT_FLAG=<0|1> and BENIGN_FLAG=<0|1>, where the
flags report the verdict for the known insider and benign source IPs.
"""
import sys
import re
import math
import subprocess
from collections import defaultdict

INSIDER_IP = "10.0.1.10"   # ground-truth covert source (for labelling output)
BENIGN_IP = "10.0.1.20"    # ground-truth benign source
ENTROPY_THRESHOLD = 0.52   # normalized entropy below this => covert
                           # (measured: covert flows ~0.38-0.49, benign ~0.56-0.61;
                           #  0.52 is the midpoint with margin on both sides.
                           #  sweep this with analyze.py for the ROC curve)
NBINS = 16
INTRA_FRAME_MAX = 0.5      # ignore the long inter-frame silences


def read_flows(pcap):
    out = subprocess.run(["tcpdump", "-tt", "-n", "-r", pcap],
                         capture_output=True, text=True).stdout
    flows = defaultdict(list)
    pat = re.compile(r"^(\d+\.\d+)\s+IP\s+(\d+\.\d+\.\d+\.\d+)\.\d+\s+>")
    for line in out.splitlines():
        m = pat.match(line)
        if m:
            flows[m.group(2)].append(float(m.group(1)))
    return flows


def gaps_of(timestamps):
    ts = sorted(timestamps)
    return [ts[i] - ts[i - 1] for i in range(1, len(ts))
            if (ts[i] - ts[i - 1]) < INTRA_FRAME_MAX]


def normalized_entropy(gaps):
    if len(gaps) < 4:
        return 1.0
    lo, hi = min(gaps), max(gaps)
    if hi <= lo:
        return 0.0
    counts = [0] * NBINS
    for g in gaps:
        idx = int((g - lo) / (hi - lo) * (NBINS - 1))
        counts[idx] += 1
    total = sum(counts)
    h = 0.0
    for c in counts:
        if c:
            p = c / total
            h -= p * math.log2(p)
    return h / math.log2(NBINS)


def main():
    pcap = sys.argv[1] if len(sys.argv) > 1 else "/tmp/mon.pcap"
    flows = read_flows(pcap)
    verdict = {}
    for ip, ts in sorted(flows.items()):
        g = gaps_of(ts)
        e = normalized_entropy(g)
        is_covert = 1 if (len(g) >= 8 and e < ENTROPY_THRESHOLD) else 0
        verdict[ip] = is_covert
        print("FLOW ip=%s packets=%d gaps=%d norm_entropy=%.3f verdict=%s"
              % (ip, len(ts), len(g), e, "COVERT" if is_covert else "BENIGN"))
    print("COVERT_FLAG=%d" % verdict.get(INSIDER_IP, 0))
    print("BENIGN_FLAG=%d" % verdict.get(BENIGN_IP, 0))


if __name__ == "__main__":
    main()
