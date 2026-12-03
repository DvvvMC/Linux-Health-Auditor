"""Read-only network inventory and listening-socket audit for Linux.

The collector uses the `ip` and `ss` utilities with argument lists and
bounded timeouts. DNS configuration is read from resolv.conf. No network
configuration or firewall state is changed.
"""

from dataclasses import dataclass
import ipaddress
import json
from pathlib import Path
import re
import subprocess


@dataclass(frozen=True)
class IPAddressInfo:
    """One IPv4 or IPv6 address assigned to an interface."""

    family: str
    address: str
    prefix_length: int
    scope: str | None


@dataclass(frozen=True)
class NetworkInterface:
    """Link-level details and assigned addresses for one interface."""

    name: str
    ifindex: int
    mtu: int | None
    state: str
    mac_address: str | None
    flags: tuple[str, ...]
    addresses: tuple[IPAddressInfo, ...]


@dataclass(frozen=True)
class RouteInfo:
    """A route reported by the kernel routing table."""

    destination: str
    gateway: str | None
    interface: str | None
    protocol: str | None
    scope: str | None
    metric: int | None
    table: str | int | None

    @property
    def is_default(self) -> bool:
        """Whether this route represents a default route."""
        return self.destination in {"default", "0.0.0.0/0", "::/0"}


@dataclass(frozen=True)
class DnsServer:
    """A nameserver configured in resolv.conf."""

    address: str


@dataclass(frozen=True)
class ListeningSocket:
    """A TCP or UDP socket bound to a local address and port."""

    protocol: str
    local_address: str
    local_port: int | None
    state: str


@dataclass(frozen=True)
class NetworkAuditResult:
    """Structured results from the network audit."""

    interfaces: tuple[NetworkInterface, ...]
    routes: tuple[RouteInfo, ...]
    dns_servers: tuple[DnsServer, ...]
    listening_sockets: tuple[ListeningSocket, ...]


def _run_command(command: list[str], timeout: int = 10) -> str:
    """Run a read-only system command without invoking a shell."""
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    return result.stdout


def run_ip_addresses() -> str:
    """Return interface and address information as JSON."""
    return _run_command(["ip", "-j", "address", "show"])


def run_ip_routes() -> str:
    """Return kernel routes as JSON."""
    return _run_command(["ip", "-j", "route", "show", "table", "all"])


def run_ss_listeners() -> str:
    """Return TCP and UDP listening sockets without process details."""
    return _run_command(["ss", "-H", "-l", "-n", "-t", "-u"])


def _load_json_list(output: str, description: str) -> list[dict]:
    """Decode a JSON array and validate that each entry is an object."""
    try:
        document = json.loads(output)
    except json.JSONDecodeError as error:
        raise ValueError(f"{description} output is not valid JSON") from error

    if not isinstance(document, list):
        raise ValueError(f"{description} JSON root must be a list")
    if any(not isinstance(item, dict) for item in document):
        raise ValueError(f"Every {description} entry must be an object")
    return document


def parse_ip_addresses(output: str) -> list[NetworkInterface]:
    """Parse `ip -j address show` output into interface records."""
    records = _load_json_list(output, "ip address")
    interfaces: list[NetworkInterface] = []

    for index, record in enumerate(records):
        name = record.get("ifname")
        if not isinstance(name, str) or not name:
            raise ValueError(f"Missing interface name at entry {index}")

        ifindex = record.get("ifindex")
        if isinstance(ifindex, bool) or not isinstance(ifindex, int) or ifindex < 0:
            raise ValueError(f"Invalid interface index for {name}")

        mtu = record.get("mtu")
        if mtu is not None and (
            isinstance(mtu, bool) or not isinstance(mtu, int) or mtu < 0
        ):
            raise ValueError(f"Invalid MTU for {name}")

        state = record.get("operstate", "UNKNOWN")
        mac = record.get("address")
        flags = record.get("flags", [])
        raw_addresses = record.get("addr_info", [])

        if not isinstance(state, str):
            raise ValueError(f"Invalid operational state for {name}")
        if mac is not None and not isinstance(mac, str):
            raise ValueError(f"Invalid hardware address for {name}")
        if not isinstance(flags, list) or any(
            not isinstance(flag, str) for flag in flags
        ):
            raise ValueError(f"Invalid interface flags for {name}")
        if not isinstance(raw_addresses, list):
            raise ValueError(f"Invalid address list for {name}")

        addresses: list[IPAddressInfo] = []
        for address_record in raw_addresses:
            if not isinstance(address_record, dict):
                raise ValueError(f"Invalid address entry for {name}")

            family = address_record.get("family")
            local = address_record.get("local")
            prefix = address_record.get("prefixlen")
            scope = address_record.get("scope")

            if family not in {"inet", "inet6"}:
                raise ValueError(f"Unsupported address family for {name}")
            if not isinstance(local, str):
                raise ValueError(f"Invalid IP address for {name}")
            if isinstance(prefix, bool) or not isinstance(prefix, int):
                raise ValueError(f"Invalid prefix length for {name}")
            try:
                parsed_ip = ipaddress.ip_address(local)
            except ValueError as error:
                raise ValueError(f"Invalid IP address for {name}: {local}") from error
            if (family == "inet") != (parsed_ip.version == 4):
                raise ValueError(f"Address family mismatch for {name}")
            max_prefix = 32 if parsed_ip.version == 4 else 128
            if not 0 <= prefix <= max_prefix:
                raise ValueError(f"Prefix length out of range for {name}")
            if scope is not None and not isinstance(scope, str):
                raise ValueError(f"Invalid address scope for {name}")

            addresses.append(
                IPAddressInfo(
                    family=family,
                    address=local,
                    prefix_length=prefix,
                    scope=scope,
                )
            )

        interfaces.append(
            NetworkInterface(
                name=name,
                ifindex=ifindex,
                mtu=mtu,
                state=state,
                mac_address=mac,
                flags=tuple(flags),
                addresses=tuple(addresses),
            )
        )

    return interfaces


def parse_ip_routes(output: str) -> list[RouteInfo]:
    """Parse `ip -j route show table all` output."""
    records = _load_json_list(output, "ip route")
    routes: list[RouteInfo] = []

    for index, record in enumerate(records):
        destination = record.get("dst", "default")
        if not isinstance(destination, str) or not destination:
            raise ValueError(f"Invalid route destination at entry {index}")

        gateway = record.get("gateway")
        interface = record.get("dev")
        protocol = record.get("protocol")
        scope = record.get("scope")
        metric = record.get("metric")
        table = record.get("table")

        for field, value in (
            ("gateway", gateway),
            ("interface", interface),
            ("protocol", protocol),
            ("scope", scope),
        ):
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Invalid {field} in route entry {index}")

        if metric is not None and (
            isinstance(metric, bool) or not isinstance(metric, int) or metric < 0
        ):
            raise ValueError(f"Invalid route metric at entry {index}")
        if table is not None and not isinstance(table, (str, int)):
            raise ValueError(f"Invalid route table at entry {index}")

        routes.append(
            RouteInfo(
                destination=destination,
                gateway=gateway,
                interface=interface,
                protocol=protocol,
                scope=scope,
                metric=metric,
                table=table,
            )
        )

    return routes


def parse_resolv_conf(output: str) -> list[DnsServer]:
    """Extract nameserver directives from resolv.conf text."""
    servers: list[DnsServer] = []
    seen: set[str] = set()

    for line_number, line in enumerate(output.splitlines(), start=1):
        content = line.split("#", maxsplit=1)[0].split(";", maxsplit=1)[0].strip()
        if not content:
            continue

        parts = content.split()
        if parts[0] != "nameserver":
            continue
        if len(parts) != 2:
            raise ValueError(f"Invalid nameserver directive on line {line_number}")

        address = parts[1]
        try:
            ipaddress.ip_address(address)
        except ValueError as error:
            raise ValueError(
                f"Invalid DNS server address on line {line_number}: {address}"
            ) from error

        if address not in seen:
            servers.append(DnsServer(address=address))
            seen.add(address)

    return servers


def _parse_socket_endpoint(endpoint: str) -> tuple[str, int | None]:
    """Split an ss local endpoint into address and numeric port."""
    if endpoint.startswith("["):
        closing = endpoint.find("]")
        if closing == -1 or closing + 1 >= len(endpoint) or endpoint[closing + 1] != ":":
            raise ValueError(f"Invalid socket endpoint: {endpoint}")
        address = endpoint[1:closing]
        port_text = endpoint[closing + 2 :]
    else:
        if ":" not in endpoint:
            raise ValueError(f"Invalid socket endpoint: {endpoint}")
        address, port_text = endpoint.rsplit(":", maxsplit=1)

    if not address:
        address = "*"
    if port_text == "*":
        return address, None

    if not port_text.isdigit():
        raise ValueError(f"Invalid socket port: {endpoint}")
    port = int(port_text)
    if not 0 <= port <= 65535:
        raise ValueError(f"Socket port out of range: {endpoint}")
    return address, port


def parse_ss_listeners(output: str) -> list[ListeningSocket]:
    """Parse the stable leading columns emitted by `ss -H -l -n -t -u`."""
    sockets: list[ListeningSocket] = []

    for line_number, line in enumerate(output.splitlines(), start=1):
        if not line.strip():
            continue

        parts = line.split()
        if len(parts) < 5:
            raise ValueError(f"Invalid ss output on line {line_number}")

        protocol, state = parts[0], parts[1]
        if protocol not in {"tcp", "tcp6", "udp", "udp6"}:
            raise ValueError(f"Unsupported socket protocol on line {line_number}")

        local_address, local_port = _parse_socket_endpoint(parts[4])
        sockets.append(
            ListeningSocket(
                protocol=protocol,
                local_address=local_address,
                local_port=local_port,
                state=state,
            )
        )

    return sockets


def collect_network_audit(
    resolv_conf_path: Path = Path("/etc/resolv.conf"),
) -> NetworkAuditResult:
    """Collect interfaces, routes, DNS servers, and listening sockets."""
    interfaces = parse_ip_addresses(run_ip_addresses())
    routes = parse_ip_routes(run_ip_routes())
    dns_servers = parse_resolv_conf(resolv_conf_path.read_text(encoding="utf-8"))
    listeners = parse_ss_listeners(run_ss_listeners())

    return NetworkAuditResult(
        interfaces=tuple(interfaces),
        routes=tuple(routes),
        dns_servers=tuple(dns_servers),
        listening_sockets=tuple(listeners),
    )
