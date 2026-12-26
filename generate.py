#!/usr/bin/env python3
"""Generate a FortiGate CLI configuration for a small site from a JSON file."""

import argparse
import ipaddress
import json
import re
import sys

_NAME = re.compile(r"[A-Za-z0-9_-]+")


def name(value: str, max_length: int = 35) -> str:
    """Accept only safe object names, so input cannot inject CLI commands."""
    if not isinstance(value, str) or len(value) > max_length or not _NAME.fullmatch(value):
        raise ValueError(f"invalid name: {value!r}")
    return value


def address(value: str) -> str:
    return str(ipaddress.IPv4Address(value))


def block(path: str, entries: list[tuple[str, list[str]]]) -> list[str]:
    lines = [f"config {path}"]
    for key, settings in entries:
        lines += [f"    edit {key}", *(f"        {item}" for item in settings), "    next"]
    return [*lines, "end", ""]


def render(site: dict) -> str:
    wan = site["wan"]
    wan_name = name(wan["interface"], 15)
    wan_ip = ipaddress.IPv4Interface(wan["ip"])
    gateway = ipaddress.IPv4Address(wan["gateway"])
    if gateway not in wan_ip.network:
        raise ValueError("WAN gateway is outside the WAN subnet")

    interfaces = [
        (
            f'"{wan_name}"',
            [
                "set mode static",
                f"set ip {wan_ip.ip} {wan_ip.netmask}",
                "set allowaccess ping",
                "set role wan",
            ],
        )
    ]
    dhcp, policies = [], []
    seen_ids, seen_networks = set(), [wan_ip.network]

    for index, vlan in enumerate(site["vlans"], start=1):
        vlan_name = name(vlan["name"], 15)
        vlan_id = int(vlan["id"])
        ip = ipaddress.IPv4Interface(vlan["ip"])
        if not 1 <= vlan_id <= 4094 or vlan_id in seen_ids:
            raise ValueError(f"invalid or duplicate VLAN ID: {vlan_id}")
        if any(ip.network.overlaps(other) for other in seen_networks):
            raise ValueError(f"overlapping subnet: {ip.network}")
        seen_ids.add(vlan_id)
        seen_networks.append(ip.network)

        interfaces.append(
            (
                f'"{vlan_name}"',
                [
                    'set vdom "root"',
                    f'set interface "{name(site["lan_interface"], 15)}"',
                    f"set vlanid {vlan_id}",
                    f"set ip {ip.ip} {ip.netmask}",
                    "set allowaccess ping",
                    "set role lan",
                ],
            )
        )

        if "dhcp" in vlan:
            start, end = (address(vlan["dhcp"][key]) for key in ("start", "end"))
            first, last = ipaddress.IPv4Address(start), ipaddress.IPv4Address(end)
            if first not in ip.network or last not in ip.network or first > last:
                raise ValueError(f"invalid DHCP range for {vlan_name}")
            dhcp.append(
                (
                    str(index),
                    [
                        f'set interface "{vlan_name}"',
                        f"set default-gateway {ip.ip}",
                        f"set netmask {ip.netmask}",
                        "set dns-service default",
                        "config ip-range",
                        "    edit 1",
                        f"        set start-ip {start}",
                        f"        set end-ip {end}",
                        "    next",
                        "end",
                    ],
                )
            )

        if vlan.get("internet_services"):
            services = " ".join(f'"{name(s)}"' for s in vlan["internet_services"])
            policies.append(
                (
                    str(index),
                    [
                        f'set name "{vlan_name}-to-internet"',
                        f'set srcintf "{vlan_name}"',
                        f'set dstintf "{wan_name}"',
                        'set srcaddr "all"',
                        'set dstaddr "all"',
                        "set action accept",
                        'set schedule "always"',
                        f"set service {services}",
                        "set nat enable",
                        "set logtraffic all",
                    ],
                )
            )

    lines = ["config system global", f'    set hostname "{name(site["hostname"])}"', "end", ""]
    lines += block("system interface", interfaces)
    if dhcp:
        lines += block("system dhcp server", dhcp)
    lines += block("router static", [("1", [f"set gateway {gateway}", f'set device "{wan_name}"'])])
    if policies:
        lines += block("firewall policy", policies)
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site_file", help="JSON file describing the site")
    args = parser.parse_args()
    try:
        with open(args.site_file, encoding="utf-8") as handle:
            print(render(json.load(handle)), end="")
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"Error: {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
