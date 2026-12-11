#!/usr/bin/env python3
"""
analyze.py -- experimental-evaluation harness for the detector.

Give it one or more tcpdump captures (e.g. collected under different covert
timing settings). For every flow it computes the normalized inter-packet-delay
entropy and labels it by source IP (10.0.1.10 = covert ground truth,
10.0.1.20 = benign ground truth). It then sweeps the detector's entropy
threshold and reports, at each threshold, the confusion matrix (TP/FP/TN/FN) and
the derived Precision, Recall, F1 and false-positive rate -- i.e. the
detection / false-positive trade-off and an ROC-style curve for the report.

    python3 analyze.py /tmp/mon.pcap [more.pcap ...]

Stdlib only; reuses the entropy routine from detector.py.
"""
import sys
from detector import read_flows, gaps_of, normalized_entropy, INSIDER_IP, BENIGN_IP


def collect(pcaps):
    samples = []  # (entropy, is_covert_truth)
    for p in pcaps:
        flows = read_flows(p)
        for ip, ts in flows.items():
            g = gaps_of(ts)
            if len(g) < 8:
                continue
            e = normalized_entropy(g)
            if ip == INSIDER_IP:
                samples.append((e, 1))
            elif ip == BENIGN_IP:
                samples.append((e, 0))
    return samples


def metrics(samples, thr):
    tp = fp = tn = fn = 0
    for e, truth in samples:
        pred = 1 if e < thr else 0
        if pred and truth:
            tp += 1
        elif pred and not truth:
            fp += 1
        elif not pred and not truth:
            tn += 1
        else:
            fn += 1
    return tp, fp, tn, fn


def main():
    if len(sys.argv) < 2:
        print("usage: analyze.py <pcap> [pcap ...]")
        return
    samples = collect(sys.argv[1:])
    print("collected %d labelled flows (%d covert, %d benign)\n"
          % (len(samples), sum(t for _, t in samples),
             sum(1 - t for _, t in samples)))
    print("%-6s %4s %4s %4s %4s  %6s %6s %6s %6s"
          % ("thr", "TP", "FP", "TN", "FN", "Prec", "Rec", "F1", "FPR"))
    best = (None, -1.0)
    thr = 0.30
    while thr <= 0.951:
        tp, fp, tn, fn = metrics(samples, thr)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        fpr = fp / (fp + tn) if fp + tn else 0.0
        print("%-6.2f %4d %4d %4d %4d  %6.3f %6.3f %6.3f %6.3f"
              % (thr, tp, fp, tn, fn, prec, rec, f1, fpr))
        if f1 > best[1]:
            best = (thr, f1)
        thr += 0.05
    print("\nbest F1 = %.3f at entropy threshold %.2f" % (best[1], best[0]))


if __name__ == "__main__":
    main()
