#!/usr/bin/env python3
"""Scan a /24 subnet for Epson printers that answer the SNMP model-name OID.

Usage:
    python find_epson.py                # auto-detect local subnet
    python find_epson.py 192.168.1      # scan 192.168.1.1-254

Only reads the model name - nothing is written to the printer.
"""
import ipaddress
import socket
import sys
from concurrent.futures import ThreadPoolExecutor

from reset_epson import MODEL_NAME_OID, SnmpTransport


def local_subnet():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    finally:
        s.close()
    return ".".join(ip.split(".")[:3])


def probe(host):
    try:
        t = SnmpTransport(host, timeout=0.7)
        name = t.get_model_name()
        return host, name
    except Exception:
        return None


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else local_subnet()
    net = ipaddress.ip_network(prefix + ".0/24", strict=False)
    print("Scanning %s (SNMP model name)..." % net, flush=True)
    hosts = [str(h) for h in net.hosts()]
    found = []
    with ThreadPoolExecutor(max_workers=64) as ex:
        for res in ex.map(probe, hosts):
            if res:
                found.append(res)
                print("  %-15s %s" % res, flush=True)
    if not found:
        print("No Epson SNMP responders found.\n"
              "  - printer must be on the same Wi-Fi/LAN as this PC\n"
              "  - SNMP may be disabled in Web Config (Network > SNMP)\n"
              "  - some routers block client-to-client traffic (AP isolation)")
        return 1
    print("\nUse: python reset_epson.py --host <IP> read")
    return 0


if __name__ == "__main__":
    sys.exit(main())
