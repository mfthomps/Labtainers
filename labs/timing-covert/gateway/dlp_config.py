# dlp_config.py -- data-loss-prevention configuration for the gateway.
# Tokens are replaced per student by parameter.config (same values as the
# insider), so the DLP engine is seeded with the real secret to scan for.
SECRET       = CCSECRET   # sensitive value the DLP engine looks for in payloads
CARRIER_PORT = CCPORT     # UDP port of the traffic to inspect
