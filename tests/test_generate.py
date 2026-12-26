import json
import unittest
from pathlib import Path

from generate import render

EXAMPLE = Path(__file__).parent.parent / "example-site.json"


def site():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


class RenderTest(unittest.TestCase):
    def test_example(self):
        config = render(site())
        self.assertIn('set hostname "SAMPLE-SITE-01"', config)
        self.assertIn('set name "office-to-internet"', config)
        self.assertNotIn("cameras-to-internet", config)

    def test_rejects_command_injection(self):
        data = site()
        data["hostname"] = 'x"\nconfig system admin'
        with self.assertRaises(ValueError):
            render(data)

    def test_rejects_overlapping_subnets(self):
        data = site()
        data["vlans"][1]["ip"] = "10.10.10.2/24"
        with self.assertRaises(ValueError):
            render(data)

    def test_rejects_dhcp_range_outside_subnet(self):
        data = site()
        data["vlans"][0]["dhcp"]["end"] = "10.99.0.1"
        with self.assertRaises(ValueError):
            render(data)


if __name__ == "__main__":
    unittest.main()
