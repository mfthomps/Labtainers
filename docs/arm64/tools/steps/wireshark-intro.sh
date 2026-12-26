#!/bin/bash
# The wireshark-intro deliverable: the packet with the invalid password, saved as
# invalidpassword.pcap (tshark does what the lab's Wireshark export does).
docker exec -u ubuntu -w /home/ubuntu wireshark-intro.wireshark-intro.student sh -c \
  "tshark -r telnet.pcap -Y 'frame contains \"john-password\"' -F pcap -w invalidpassword.pcap && ls -l invalidpassword.pcap"
