#!/bin/bash
# BASELINE run (shaper OFF). Start this first, then run send_secret.sh on the
# insider. Its stdout (DECODED_SECRET=...) is the graded baseline artifact.
cd "$HOME"
echo "[receiver] baseline decode (no shaper) -- listening..."
python3 covert_receiver.py 45
