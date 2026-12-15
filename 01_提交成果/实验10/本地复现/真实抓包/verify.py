#!/usr/bin/env python3
"""Offline checks for lab 10. Run python3 verify.py [directory] with TShark on PATH."""
import hashlib
import ipaddress
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

FIELDS = """frame.number frame.time_relative frame.len frame.cap_len frame.interface_name
frame.interface_description eth.type eth.src eth.dst arp.hw.type arp.proto.type
arp.hw.size arp.proto.size arp.opcode arp.src.hw_mac arp.src.proto_ipv4 arp.dst.hw_mac
arp.dst.proto_ipv4 ip.version ip.src ip.dst ip.proto ip.ttl icmp.type icmp.code icmp.ident
icmp.seq icmp.resp_to icmp.checksum.status icmp.data""".split()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def first(pattern, text):
    match = re.search(pattern, text, flags=re.M)
    require(match, f"Log mismatch for {pattern!r}")
    return match.groups()


def expect(frame, **fields):
    for key, value in fields.items():
        key = key.replace("__", ".")
        require(frame[key] == str(value),
                f"Frame {frame['frame.number']} {key} = {frame[key]!r}, expected {value}")


def decode(path):
    args = ["tshark", "-n", "-r", str(path), "-T", "fields"]
    for name in FIELDS:
        args.extend(["-e", name])
    output = subprocess.check_output(args, text=True)
    frames = []
    for line in output.splitlines():
        cols = line.split("\t")
        require(len(cols) == len(FIELDS), "Unexpected TShark fields")
        frames.append(dict(zip(FIELDS, cols)))
    return frames


def verify(folder):
    inputs = ["arp10.pcapng", "local.txt", "gateway.txt", "remote.txt", "dump.log"]
    hashes = {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in inputs}
    local, gateway, remote, dump = [(folder / name).read_text() for name in inputs[1:]]
    host, hexmask, broadcast = first(r"\binet ([\d.]+) netmask (0x[\da-f]+) broadcast ([\d.]+)", local)
    mask = str(ipaddress.IPv4Address(int(hexmask, 16)))
    net = ipaddress.ip_network(f"{host}/{mask}", strict=False)
    gw, dev = first(r"gateway: ([\d.]+)\s+interface: (\w+)", local)
    mac, = first(r"\bether ([0-9a-f:]+)", local)
    require("status: active" in local and str(net.broadcast_address) == broadcast, "Wi-Fi configuration")
    require(ipaddress.IPv4Address(gw) in net, "Gateway must be on link")
    target, = first(rf"\$ ipconfig getoption {dev} domain_name_server\n([\d.]+)", remote)
    require(ipaddress.IPv4Address(target) not in net, "Target must be off link")
    require(f"$ route -n get -ifscope {dev} {target}" in remote and
            first(r"route to: ([\d.]+)\s+destination: default\s+mask: default\s+gateway: ([\d.]+)\s+interface: (\w+)", remote)
            == (target, gw, dev), "Scoped route disagrees with default gateway")
    cache = rf"^\? \({re.escape(gw)}\) at ([0-9a-f:]+) on {dev} ifscope \[ethernet\]$"
    deleted = f"$ arp -d {gw} ifscope {dev}\n{gw} ({gw}) deleted"
    require(gateway.count(deleted) == 1, "Expected one scoped gateway deletion")
    before, after = gateway.split(deleted)
    snapshots = [first(cache, log)[0] for log in (local, before, after, remote)]
    normalized = [":".join(f"{int(part, 16):02x}" for part in row.split(":")) for row in snapshots]
    require(len(set(normalized)) == 1, "Gateway MAC addresses differ in logs")
    gwmac = normalized[0]
    frames = decode(folder / inputs[0])
    require(len(frames) == 12, f"Expected 12 frames, found {len(frames)}")
    require(f"Packets captured: {len(frames)}" in dump and
            f"interface 'Wi-Fi: {dev}': {len(frames)}/0 " in dump, "Capture count or drop mismatch")
    for i, f in enumerate(frames, 1):
        expect(f, frame__number=i, frame__len=f["frame.cap_len"], frame__interface_name=dev,
               frame__interface_description="Wi-Fi")
        if i > 1:
            require(Decimal(f["frame.time_relative"]) > Decimal(frames[i-2]["frame.time_relative"]),
                    f"Frame {i} timestamp out of order")
    for f in frames[:2]:
        expect(f, eth__type="0x0806", arp__hw__type=1, arp__proto__type="0x0800",
               arp__hw__size=6, arp__proto__size=4, arp__src__hw_mac=f["eth.src"])
    expect(frames[0], eth__src=mac, eth__dst="ff:ff:ff:ff:ff:ff", arp__opcode=1,
           arp__src__proto_ipv4=host, arp__dst__proto_ipv4=gw, arp__dst__hw_mac="00:00:00:00:00:00")
    expect(frames[1], eth__src=gwmac, eth__dst=mac, arp__opcode=2,
           arp__src__proto_ipv4=gw, arp__dst__proto_ipv4=host, arp__dst__hw_mac=mac)

    def interval(frame1, frame2):
        return float((Decimal(frame2["frame.time_relative"]) - Decimal(frame1["frame.time_relative"])) * 1000)

    pairs = []
    for ip, log, start, count in [(gw, after, 3, 1), (target, remote, 5, 4)]:
        cmd = "$ ping " + (f"-b {dev} " if ip == target else "") + f"-c {count} "
        require(any(line.startswith(cmd) and line.endswith(" " + ip) for line in log.splitlines()),
                f"Missing ping command for {ip}")
        require(f"{count} packets transmitted, {count} packets received, 0.0% packet loss" in log,
                f"Unexpected ping summary for {ip}")
        replies = re.findall(rf"64 bytes from {re.escape(ip)}: icmp_seq=(\d+) ttl=(\d+) time=([\d.]+) ms", log)
        require(len(replies) == count, f"Incomplete ping output for {ip}")
        ident = frames[start-1]["icmp.ident"]
        require(ident, "Missing ICMP ID")
        for seq, (log_seq, ttl, rtt) in enumerate(replies):
            number = start + 2 * seq
            request, reply = frames[number-1:number+1]
            require(seq == int(log_seq), "Ping sequence mismatch")
            for f in (request, reply):
                expect(f, eth__type="0x0800", ip__version=4, ip__proto=1, icmp__code=0,
                       icmp__seq=seq, icmp__ident=ident, icmp__checksum__status=1)
            expect(request, eth__src=mac, eth__dst=gwmac, ip__src=host, ip__dst=ip, icmp__type=8)
            expect(reply, eth__src=gwmac, eth__dst=mac, ip__src=ip, ip__dst=host, ip__ttl=ttl,
                   icmp__type=0, icmp__resp_to=number, icmp__data=request["icmp.data"])
            require(len(bytes.fromhex(request["icmp.data"])) == 56, "Unexpected ICMP payload size")
            pairs.append(dict(request=number, reply=number+1, target=ip, id=f"0x{int(ident):04x}",
                              seq=seq, capture_interval_ms=interval(request, reply), ping_ms=float(rtt)))
        reported_mean = first(r"round-trip min/avg/max/stddev = [\d.]+/([\d.]+)/", log)[0]
        mean = sum(Decimal(rtt) for _, _, rtt in replies) / count
        require(abs(mean - Decimal(reported_mean)) <= Decimal("0.001"), "Ping mean mismatch")

    return dict(passed=True, sha256=hashes, interface=dev, host=host, mac=mac, mask=mask, network=str(net),
                gateway=gw, gateway_mac=gwmac, dhcp_dns=target, cache_snapshots=normalized,
                arp_interval_ms=interval(*frames[:2]), icmp_pairs=pairs, captured=len(frames), dropped=0,
                frames=[{k: v for k, v in f.items() if v and k != "icmp.data"} for f in frames])


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
    result = verify(folder)
    (folder / "verification.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(f"PASS: {result['captured']} frames, {result['dropped']} drops, "
          f"ARP {result['arp_interval_ms']} ms, {len(result['icmp_pairs'])} ICMP request/reply pairs")
