#!/bin/sh
set -eu
cd "$(dirname "$0")"
for f in 1 2 5; do
  tshark -nr arp10.pcapng -Y "frame.number==$f" -O eth,arp,ip,icmp >"frame$f.txt"
  grep -E '^(Frame |Ethernet II|Address Resolution Protocol|Internet Protocol Version 4|Internet Control Message Protocol|    (Source:|Destination:|Hardware |Protocol |Protocol:|Opcode:|Sender |Target |Type:|Code:|Total Length:|Identification:|Time to Live:|Source Address:|Destination Address:|Sequence Number \(BE\):))' "frame$f.txt" >"headers$f.txt"
done
