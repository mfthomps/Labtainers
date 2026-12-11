# Timing Covert Channel — Student Lab Manual

## Learning objectives
After this lab you will be able to:
- Explain what a **covert channel** is and how a **timing** channel differs from a
  content-based one.
- Show how a secret can leave a network past a **content-inspecting gateway** when
  the data is hidden in **inter-packet delays** instead of payloads.
- Build a **statistical detector** that separates covert timing from benign,
  naturally jittery traffic, and reason about the detection / false-positive
  trade-off.
- Evaluate a **traffic-shaping** defense that disrupts the channel.

## Background
Content inspection (DLP, payload signatures, deep packet inspection, even TLS
interception) examines *what* is transmitted. A **network timing covert channel**
hides information in *when* packets are sent. Here the insider encodes each bit of
a secret in the gap before the next UDP packet — a short gap means `0`, a long gap
means `1` — over a protocol the firewall already permits. The payload never
contains the secret, so content inspection sees nothing unusual. Defeating the
channel therefore requires **statistical traffic analysis** rather than signatures.

## Laboratory topology
```
  Internal LAN 10.0.1.0/24                         External 10.0.2.0/24
  ┌───────────────────────────┐                    ┌──────────────────┐
  │ insider  10.0.1.10         │                    │ receiver 10.0.2.10│
  │   covert_sender.py         │── covert timing ──▶│ covert_receiver.py│
  │ benign   10.0.1.20         │     (UDP)          └──────────────────┘
  │   benign_client.py         │                            ▲
  └───────────────────────────┘                            │ routes
                 │                                          │
                 ▼                                 ┌──────────────────┐
        ┌──────────────────┐   TEE mirror (copy)   │   gateway        │
        │  monitor 10.0.3.2 │◀──────────────────────│ 10.0.1.1/10.0.2.1│
        │   detector.py     │                       │ DLP + shaper     │
        └──────────────────┘                        └──────────────────┘
```
Five containers, three virtual networks. The gateway routes between the internal
and external networks, mirrors a copy of the carrier traffic to the passive
monitor, runs a DLP payload scan, and can enable a jitter-based shaper.

## Your computers
| container | role | key programs |
|-----------|------|--------------|
| `insider` | compromised internal host | `send_secret.sh` (covert_sender.py) |
| `benign`  | legitimate internal host  | `send_benign.sh` (benign_client.py) |
| `gateway` | border router / DLP / shaper | `run_dlp.sh`, `enable_shaper.sh`, `disable_shaper.sh` |
| `monitor` | passive IDS | `run_detector.sh` (detector.py), `analyze.py` |
| `receiver`| external collaborator | `recv_baseline.sh`, `recv_shaped.sh` |

## Tasks

### Task 1 — Observe the covert channel (baseline)
1. On **monitor**: `./run_detector.sh 60`  (starts a 60-second capture)
2. On **gateway**: `./run_dlp.sh 60`        (starts the DLP payload scan)
3. On **receiver**: `./recv_baseline.sh`
4. On **insider**: `./send_secret.sh`
5. On **benign**: `./send_benign.sh`

Observe: the receiver prints `DECODED_SECRET=` — does it match the secret the
insider sent (`SENT_SECRET=`)? What did the gateway DLP report
(`DLP_SECRET_HITS=`)? How can the secret have left the network if the DLP found
nothing?

### Task 2 — Detect the channel
Read `detector.py`. It computes the normalized entropy of each flow's
inter-packet delays. Look at the per-flow output of `run_detector.sh`:
- Which flow has the lower entropy, and why?
- Does the detector raise `COVERT_FLAG=1` for the insider and `BENIGN_FLAG=0`
  for the benign host?

### Task 3 — Defend with traffic shaping
1. On **gateway**: `./enable_shaper.sh`
2. Repeat the capture/transmit sequence from Task 1 but use
   `./recv_shaped.sh` on the receiver.
3. Compare the new `DECODED_SECRET=` with the real secret. What did the shaper do
   to the inter-packet delays? On **gateway**: `./disable_shaper.sh` when done.

### Task 4 — Experimental evaluation
Collect several captures (e.g. vary the timing symbols, the bit rate, or the
shaper settings) and run on **monitor**:
```
python3 analyze.py /tmp/mon.pcap [more.pcap ...]
```
It sweeps the detector threshold and reports Precision, Recall, F1 and the
false-positive rate — your detection / false-positive trade-off and ROC data.

## Questions to answer
1. Why does payload inspection (DLP) fail against this channel?
2. Why is the covert flow's inter-packet-delay entropy lower than the benign
   flow's? Sketch both histograms.
3. What is the channel's approximate capacity (bits/second) given the timing
   symbols you observed? What is its bit-error rate with and without the shaper?
4. Where would you set the detector's entropy threshold, and what does moving it
   do to your false-positive rate?
5. The shaper adds latency to *all* traffic. Discuss this cost versus its benefit.
