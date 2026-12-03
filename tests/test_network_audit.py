"""Unit tests for the read-only network audit module."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from src.network_audit import (
    collect_network_audit,
    parse_ip_addresses,
    parse_ip_routes,
    parse_resolv_conf,
    parse_ss_listeners,
)


class ParseIPAddressesTests(unittest.TestCase):
    def test_parses_interfaces_and_ipv4_ipv6_addresses(self):
        output = json.dumps([
            {
                "ifindex": 2,
                "ifname": "enp3s0",
                "flags": ["BROADCAST", "UP", "LOWER_UP"],
                "mtu": 1500,
                "operstate": "UP",
                "address": "00:11:22:33:44:55",
                "addr_info": [
                    {"family": "inet", "local": "192.0.2.10", "prefixlen": 24, "scope": "global"},
                    {"family": "inet6", "local": "2001:db8::10", "prefixlen": 64, "scope": "global"},
                ],
            }
        ])
        result = parse_ip_addresses(output)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].name, "enp3s0")
        self.assertEqual(result[0].mtu, 1500)
        self.assertEqual(result[0].addresses[0].address, "192.0.2.10")
        self.assertEqual(result[0].addresses[1].family, "inet6")

    def test_accepts_interface_without_addresses(self):
        result = parse_ip_addresses(
            '[{"ifindex":1,"ifname":"lo","flags":["LOOPBACK"],"operstate":"UNKNOWN","addr_info":[]}]'
        )
        self.assertEqual(result[0].addresses, ())

    def test_rejects_invalid_json_root(self):
        with self.assertRaisesRegex(ValueError, "root must be a list"):
            parse_ip_addresses("{}")

    def test_rejects_invalid_interface_index(self):
        with self.assertRaisesRegex(ValueError, "interface index"):
            parse_ip_addresses('[{"ifindex":"2","ifname":"eth0"}]')

    def test_rejects_address_family_mismatch(self):
        output = (
            '[{"ifindex":2,"ifname":"eth0","addr_info":'
            '[{"family":"inet","local":"2001:db8::1","prefixlen":64}]}]'
        )
        with self.assertRaisesRegex(ValueError, "family mismatch"):
            parse_ip_addresses(output)


class ParseIPRoutesTests(unittest.TestCase):
    def test_parses_default_and_connected_routes(self):
        output = json.dumps([
            {"dst": "default", "gateway": "192.0.2.1", "dev": "eth0", "protocol": "dhcp", "metric": 100, "table": "main"},
            {"dst": "192.0.2.0/24", "dev": "eth0", "scope": "link", "table": 254},
        ])
        result = parse_ip_routes(output)

        self.assertEqual(len(result), 2)
        self.assertTrue(result[0].is_default)
        self.assertEqual(result[0].gateway, "192.0.2.1")
        self.assertFalse(result[1].is_default)
        self.assertEqual(result[1].table, 254)

    def test_rejects_negative_metric(self):
        with self.assertRaisesRegex(ValueError, "metric"):
            parse_ip_routes('[{"dst":"default","metric":-1}]')


class ParseResolvConfTests(unittest.TestCase):
    def test_parses_and_deduplicates_nameservers(self):
        result = parse_resolv_conf(
            "# generated file\n"
            "nameserver 1.1.1.1\n"
            "nameserver 2001:4860:4860::8888 # ipv6\n"
            "nameserver 1.1.1.1\n"
            "search example.test\n"
        )
        self.assertEqual(
            [item.address for item in result],
            ["1.1.1.1", "2001:4860:4860::8888"],
        )

    def test_ignores_empty_and_non_nameserver_lines(self):
        self.assertEqual(parse_resolv_conf("search example.test\noptions edns0\n"), [])

    def test_rejects_invalid_nameserver(self):
        with self.assertRaisesRegex(ValueError, "Invalid DNS server"):
            parse_resolv_conf("nameserver not-an-ip\n")


class ParseSSListenersTests(unittest.TestCase):
    def test_parses_tcp_and_udp_sockets(self):
        output = (
            "tcp LISTEN 0 4096 0.0.0.0:22 0.0.0.0:*\n"
            "tcp LISTEN 0 128 [::]:443 [::]:*\n"
            "udp UNCONN 0 0 127.0.0.53:53 0.0.0.0:*\n"
        )
        result = parse_ss_listeners(output)

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].local_address, "0.0.0.0")
        self.assertEqual(result[0].local_port, 22)
        self.assertEqual(result[1].local_address, "::")
        self.assertEqual(result[1].local_port, 443)
        self.assertEqual(result[2].protocol, "udp")

    def test_parses_wildcard_port(self):
        result = parse_ss_listeners("udp UNCONN 0 0 *:* *:*\n")
        self.assertIsNone(result[0].local_port)

    def test_rejects_invalid_port(self):
        with self.assertRaisesRegex(ValueError, "Invalid socket port"):
            parse_ss_listeners("tcp LISTEN 0 10 0.0.0.0:abc 0.0.0.0:*\n")

    def test_rejects_incomplete_line(self):
        with self.assertRaisesRegex(ValueError, "Invalid ss output"):
            parse_ss_listeners("tcp LISTEN 0 10\n")


class CollectNetworkAuditTests(unittest.TestCase):
    @patch("src.network_audit.run_ss_listeners", return_value="tcp LISTEN 0 10 127.0.0.1:8080 0.0.0.0:*\n")
    @patch("src.network_audit.run_ip_routes", return_value='[{"dst":"default","dev":"eth0"}]')
    @patch("src.network_audit.run_ip_addresses", return_value='[{"ifindex":2,"ifname":"eth0","addr_info":[]}]')
    def test_collects_all_network_sections(self, _addresses, _routes, _listeners):
        with tempfile.TemporaryDirectory() as directory:
            resolv_conf = Path(directory) / "resolv.conf"
            resolv_conf.write_text("nameserver 9.9.9.9\n", encoding="utf-8")
            result = collect_network_audit(resolv_conf)

        self.assertEqual(result.interfaces[0].name, "eth0")
        self.assertTrue(result.routes[0].is_default)
        self.assertEqual(result.dns_servers[0].address, "9.9.9.9")
        self.assertEqual(result.listening_sockets[0].local_port, 8080)


if __name__ == "__main__":
    unittest.main()
