#!/bin/bash
# Run the covert sender. Start the receiver (recv_baseline.sh / recv_shaped.sh)
# BEFORE running this so it is listening when the frames arrive.
cd "$HOME"
echo "[insider] transmitting the secret over the timing covert channel..."
python3 covert_sender.py
