# Timing Covert Channel — Instructor / Solution Guide

## Laboratory architecture
Five containers across three virtual networks (see `config/start.config`):

| container | networks | role |
|-----------|----------|------|
| insider  | INSIDE 10.0.1.10 | runs `covert_sender.py` |
| benign   | INSIDE 10.0.1.20 | runs `benign_client.py` |
| gateway  | INSIDE 10.0.1.1, OUTSIDE 10.0.2.1, MON 10.0.3.1 | routes, DLP, TEE mirror, shaper |
| monitor  | MON 10.0.3.2 | runs `detector.py` |
| receiver | OUTSIDE 10.0.2.10 | runs `covert_receiver.py` |

The gateway's `rc.local` enables `ip_forward` and installs an `iptables ... -j TEE
--gateway 10.0.3.2` rule in the `mangle` PREROUTING chain that mirrors a copy of
all inbound inside-UDP to the monitor (same mechanism as the stock `snort` lab).
The monitor is therefore a passive sensor off the forwarding path, which preserves
timing fidelity (the TEE copy adds well under 1 ms of jitter, versus 50/150 ms
timing symbols).

## Threat model
- **Protected asset / policy:** a secret must not leave the internal network; the
  gateway performs content inspection (DLP).
- **Attacker:** an insider process on `insider` that can read the secret and send
  permitted UDP out, but cannot place the secret in a payload (inspected). It
  colludes with `receiver` outside.
- **Capability:** controls only the *timing* of its own packets.
- **Violated property:** confidentiality / exfiltration policy, via a covert channel.
- **Defender:** the passive monitor (statistical detector) and the gateway shaper.

## Attack mechanism
`covert_sender.py` encodes `PREAMBLE + 16 secret bits`; each bit is the gap before
the next UDP packet (`T_LO`→0, `T_HI`→1). The frame is repeated 3× with a 1 s
inter-frame silence. `covert_receiver.py` segments frames on the silence,
auto-calibrates a threshold as `(min+max)/2` of each frame's gaps (the preamble
guarantees both symbols are present), decodes, and majority-votes across frames.
The receiver never learns `T_LO`/`T_HI`.

## Detection
`detector.py` computes the normalized Shannon entropy of each flow's
inter-packet-delay histogram. Covert flows are bimodal (two tight gap values) →
low entropy; benign log-normal traffic is spread → high entropy. Default threshold
`0.52`. Measured separation on the Labtainers VM: covert flows 0.38–0.49, benign
flows 0.56–0.61, so the threshold sits near the midpoint with roughly 0.06 of margin
on each side. (An earlier draft used 0.58; measurement showed the benign flow's
entropy runs lower than first assumed and sometimes dips below 0.58, which caused
occasional false positives, so the threshold was lowered. `analyze.py` sweeps the
threshold and confirms clean separation — F1 = 1.0 — anywhere in 0.45–0.55.)

## Mitigation
`enable_shaper.sh` applies `tc qdisc ... netem delay 60ms 50ms` on the egress
interface toward the external network. The added random delay (≈10–110 ms) is
comparable to the symbol separation, so the receiver can no longer threshold the
gaps and decoding fails.

## Automated assessment (see `instr_config/goals.config`)
All graded values are printed to program stdout (captured automatically) and
parsed by `instr_config/results.config`. The five objectives:

| goal | meaning | passes when |
|------|---------|-------------|
| `transfer_ok`     | covert transfer worked | `recv_baseline.sh` DECODED == `parameter.cc_secret` |
| `dlp_bypassed`    | content inspection blind | `run_dlp.sh` DLP_SECRET_HITS == 0 |
| `covert_detected` | true positive | `run_detector.sh` COVERT_FLAG == 1 |
| `benign_clean`    | no false positive | `run_detector.sh` BENIGN_FLAG == 0 |
| `mitigation_ok`   | shaper breaks channel | `recv_shaped.sh` DECODED != `parameter.cc_secret` |

The per-student secret is referenced in `goals.config` as `parameter.cc_secret`
(the Labtainers syntax for a value that `parameter.config` chooses per instance).
There is deliberately no single boolean `lab_success` goal: Labtainers evaluates a
boolean goal within one program's timestamp window, but these five objectives come
from five different programs on five containers at different times, so an AND across
them cannot be evaluated by the framework (it would always report false). The lab is
successful when all five individual objectives pass.

## Parameterization (see `config/parameter.config`)
Per student (from the lab seed): the secret (`cc_secret`, 16-bit), the timing
symbols `T_LO`/`T_HI`, and the carrier port. The gateway DLP is seeded with the
same secret so its scan is genuine. The grader references the secret as
`parameter.cc_secret` in `goals.config`.

## Expected results
- Baseline: `DECODED_SECRET == SENT_SECRET`; `FRAMES_SEEN=3`.
- DLP: `DLP_SECRET_HITS=0`, `DLP_PACKETS_SCANNED>0`.
- Detector: insider flow entropy ≈0.38–0.49 → `COVERT_FLAG=1`; benign ≈0.56–0.61 →
  `BENIGN_FLAG=0`.
- Shaped: decode wrong (bit-error rate ≈10–15 %) → `mitigation_ok` true.
- `checkwork timing-covert` reports `Y` for all five objectives.

## Known limitations / troubleshooting
- **Decoding depends on choreography:** start the receiver/monitor/DLP captures
  *before* the sender so the frames fall inside their windows. The capture windows
  (60 s) are generous.
- **Base image / `python3`:** the containers build `FROM labtainer.network2`
  (Ubuntu 20.04), which provides `python3`, `tcpdump`, `tc` and `iptables`. The
  older `labtainer.network` base is Ubuntu 16.04 and ships only Python 2, so the
  lab will not run on that base.
- **`-j TEE` support:** requires the `TEE` xtables target (present in the
  `labtainer.network2` base, as used by `snort`). If a kernel lacks it, run the
  detector capture on the gateway's inside interface instead.
- **NOPASSWD sudo** for `tcpdump`/`tc` is granted via
  `_system/etc/sudoers.d/timing-covert` on the gateway, monitor and receiver.
- If `transfer_ok` fails, confirm parameter substitution ran (the insider's
  `cc_config.py` should contain integers, not the `CC*` tokens) and that
  `goals.config` references the secret as `parameter.cc_secret` (not `$cc_secret`).
