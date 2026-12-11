#!/usr/bin/env python3
"""
benign_client.py -- a legitimate internal host.

Sends ordinary UDP traffic to the external server with NATURAL, irregular
inter-packet delays drawn from a log-normal distribution (plus clamping). The
resulting timing is high-entropy and unimodal -- i.e. it looks nothing like the
tight, bimodal timing of the covert channel. This is the traffic the detector
must NOT flag (the false-positive test).
"""
import socket
import time
import random
import sys

RECEIVER_IP = "10.0.2.10"


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9000
    duration = float(sys.argv[2]) if len(sys.argv) > 2 else 25.0
    random.seed()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    end = time.time() + duration
    n = 0
    while time.time() < end:
        sock.sendto(b"HELLO", (RECEIVER_IP, port))
        n += 1
        # log-normal gap: mean ~80 ms, heavy tail -> irregular, high entropy
        gap = random.lognormvariate(-2.5, 0.6)
        time.sleep(min(max(gap, 0.01), 0.5))
    print("BENIGN_SENT=%d" % n)


if __name__ == "__main__":
    main()
