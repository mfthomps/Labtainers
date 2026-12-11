# cc_config.py -- covert-channel configuration for the insider.
#
# The ALL-CAPS tokens below are replaced per student by parameter.config at lab
# start (do not edit them by hand). After parameterization this is valid Python.
SECRET       = CCSECRET      # 16-bit integer secret to be exfiltrated
T_LO_MS      = CCTLO         # inter-packet gap that encodes bit 0 (milliseconds)
T_HI_MS      = CCTHI         # inter-packet gap that encodes bit 1 (milliseconds)
CARRIER_PORT = CCPORT        # destination UDP port of the (permitted) carrier

N_BITS        = 16           # width of the secret, in bits
PREAMBLE      = [1, 0, 1, 0] # frame sync pattern (guarantees a 0 and a 1 gap)
REPEAT        = 3            # transmit the frame this many times (robustness)
INTER_FRAME_S = 1.0          # silence between frames (must exceed T_HI)
RECEIVER_IP   = "10.0.2.10"  # external collaborator
PAYLOAD       = b"PING"      # constant payload -- carries NO secret at all
