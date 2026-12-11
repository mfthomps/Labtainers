#!/bin/bash
# Generate legitimate, irregular background traffic. Run this during the same
# window as the covert send so the detector sees both flows at once.
cd "$HOME"
echo "[benign] generating legitimate irregular traffic for 25s..."
python3 benign_client.py 9000 25
