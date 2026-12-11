#!/usr/bin/env python3
"""
covert_sender.py -- inter-packet-delay covert channel, sender side.

The secret is NEVER placed in a payload. Instead, each bit is encoded in the
*gap* before the next carrier packet:  bit 0 -> short gap (T_LO),
bit 1 -> long gap (T_HI). A short preamble lets the receiver auto-calibrate its
threshold, and the whole frame is repeated for robustness.

Stdlib only (socket, time) -- no scapy, no raw sockets, no root required.
"""
import socket
import time
import cc_config as cfg


def bits_of(value, nbits):
    """Return the nbits of value, most-significant bit first."""
    return [(value >> (nbits - 1 - i)) & 1 for i in range(nbits)]


def main():
    frame_bits = cfg.PREAMBLE + bits_of(cfg.SECRET, cfg.N_BITS)
    print("SENT_SECRET=%d" % cfg.SECRET)
    print("SENT_BITS=%s" % "".join(str(b) for b in frame_bits))

    t_lo = cfg.T_LO_MS / 1000.0
    t_hi = cfg.T_HI_MS / 1000.0
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dst = (cfg.RECEIVER_IP, cfg.CARRIER_PORT)

    for _ in range(cfg.REPEAT):
        sock.sendto(cfg.PAYLOAD, dst)                 # anchor (frame start)
        for b in frame_bits:
            time.sleep(t_hi if b else t_lo)           # the GAP encodes the bit
            sock.sendto(cfg.PAYLOAD, dst)
        time.sleep(cfg.INTER_FRAME_S)                 # silence between frames

    print("SEND_DONE=1")


if __name__ == "__main__":
    main()
