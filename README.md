# fortigate-config-sample

A sample FortiGate configuration generator: describe a small site in JSON and get FortiOS CLI
for the hostname, WAN, VLANs, DHCP, default route and internet policies.

```bash
python3 generate.py example-site.json > site.conf
python3 -m unittest discover -s tests -t .
```

Requires Python 3.9 or later, with no extra packages.

All values are made-up examples. Review the output and try it on a lab device before any real use.
