# timing-covert — Labtainers lab

Inter-packet-delay (timing) covert-channel laboratory: an insider exfiltrates a
secret past a content-inspecting gateway by modulating only the timing of
permitted UDP traffic; a passive monitor runs a statistical detector, and the
gateway can enable a jitter mitigation.

## Install
Copy this directory into your Labtainers `labs/` folder:
```
cp -r timing-covert  <LABTAINER_DIR>/labs/
```

## Build & run
From the Labtainers student VM:
```
labtainer timing-covert        # builds all 5 containers and opens terminals
```
Then follow `docs/timing-covert.md`. Quick path:
```
monitor $  ./run_detector.sh 60
gateway $  ./run_dlp.sh 60
receiver$  ./recv_baseline.sh
insider $  ./send_secret.sh
benign  $  ./send_benign.sh
# then, for the defense:
gateway $  ./enable_shaper.sh
receiver$  ./recv_shaped.sh      (with insider ./send_secret.sh again)
gateway $  ./disable_shaper.sh
```

## Grade
```
stoplab timing-covert           # collects artifacts
checkwork timing-covert         # (instructor) evaluates goals.config
```

## File map
```
config/           start.config (5 containers, 3 nets), parameter.config, about, keywords
instr_config/     goals.config (5 objectives), results.config, pregrade.sh
dockerfiles/      one Dockerfile per container (base: labtainer.network2)
insider/          cc_config.py, covert_sender.py, send_secret.sh
benign/           benign_client.py, send_benign.sh
gateway/          dlp_config.py, dlp_scan.py, run_dlp.sh, enable/disable_shaper.sh, rc.local (routing+TEE)
receiver/         rc_config.py, covert_receiver.py, recv_baseline.sh, recv_shaped.sh
monitor/          detector.py, run_detector.sh, analyze.py (evaluation)
docs/             timing-covert.md (student manual), instructor-guide.md
```

## Notes
- All attack/detector/evaluation code is pure Python 3 standard library (no scapy,
  no raw sockets). Capture uses `tcpdump`; shaping uses `tc netem`.
- The core timing encode/decode and the entropy detector were validated by
  simulation; the full networked build must be run on a Labtainers VM.
