# rc_config.py -- receiver configuration.
# Only the carrier port is parameterized (same value as the insider). The
# receiver deliberately does NOT know the timing symbols T_LO/T_HI: it
# auto-calibrates its decision threshold from the preamble of each frame.
CARRIER_PORT = CCPORT
N_BITS   = 16
PREAMBLE = [1, 0, 1, 0]
