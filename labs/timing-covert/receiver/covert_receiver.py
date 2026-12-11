#!/usr/bin/env python3
"""
covert_receiver.py -- inter-packet-delay covert channel, receiver side.

Listens for the carrier packets from the insider, measures the gaps between
consecutive arrivals, segments the stream into frames (separated by the long
inter-frame silence), auto-calibrates a per-frame threshold, and decodes the
secret. It never learns T_LO/T_HI directly; the preamble guarantees that each
frame contains both a short and a long gap, so (min+max)/2 is a good threshold.

Prints DECODED_SECRET=<n> (or -1 if no frame could be decoded).
Stdlib only.
"""
import socket
import time
import sys
import rc_config as cfg

INSIDER_IP = "10.0.1.10"   # only decode packets from the insider
FRAME_GAP = 0.5            # a gap longer than this delimits frames (< inter-frame)


def decode_frame(gaps):
    need = len(cfg.PREAMBLE) + cfg.N_BITS
    if len(gaps) < need:
        return None
    g = gaps[:need]
    thr = (min(g) + max(g)) / 2.0
    bits = [1 if x > thr else 0 for x in g]
    if bits[:len(cfg.PREAMBLE)] != cfg.PREAMBLE:
        return None
    value = 0
    for b in bits[len(cfg.PREAMBLE):need]:
        value = (value << 1) | b
    return value


def decode_stream(stamps):
    """Given arrival timestamps, return (decoded_secret_or_-1, n_frames)."""
    # Split arrivals into frames on the long inter-frame silence.
    frames, cur = [], []
    for i in range(1, len(stamps)):
        gap = stamps[i] - stamps[i - 1]
        if gap > FRAME_GAP:
            if cur:
                frames.append(cur)
            cur = []
        else:
            cur.append(gap)
    if cur:
        frames.append(cur)

    votes = {}
    for fr in frames:
        v = decode_frame(fr)
        if v is not None:
            votes[v] = votes.get(v, 0) + 1

    best = max(votes, key=votes.get) if votes else -1
    return best, len(frames)


def main():
    listen_s = float(sys.argv[1]) if len(sys.argv) > 1 else 45.0
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", cfg.CARRIER_PORT))
    sock.settimeout(1.0)

    stamps = []
    end = time.time() + listen_s
    while time.time() < end:
        try:
            _, addr = sock.recvfrom(2048)
        except socket.timeout:
            if stamps and (time.time() - stamps[-1]) > 3.0:
                break   # traffic has stopped; done early
            continue
        if addr[0] == INSIDER_IP:
            stamps.append(time.time())

    best, n_frames = decode_stream(stamps)
    print("DECODED_SECRET=%d" % best)
    print("FRAMES_SEEN=%d PACKETS=%d" % (n_frames, len(stamps)))


if __name__ == "__main__":
    main()
