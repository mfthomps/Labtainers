#!/bin/bash
# DEFENDED run (shaper ON). Enable the shaper on the gateway first, then start
# this, then run send_secret.sh on the insider. Decoding should now FAIL, so its
# DECODED_SECRET will differ from the real secret -- the graded mitigation artifact.
cd "$HOME"
echo "[receiver] defended decode (shaper on) -- listening..."
python3 covert_receiver.py 45
