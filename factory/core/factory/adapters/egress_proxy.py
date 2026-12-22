"""Strict HTTP forward proxy policy for Docker-isolated checks."""

import ipaddress
import re
import select
import socket
import socketserver
import time
from urllib.parse import urlsplit


_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_MAX_HEADER_BYTES = 8192
_MAX_TRANSFER_BYTES = 8 * 1024 * 1024
_MAX_CLIENT_HELLO_BYTES = 65536
_MAX_TLS_RECORDS = 16


def _canonical_host(value):
    if not isinstance(value, str) or not value or value.endswith("."):
        raise ValueError("invalid host")
    try:
        host = value.encode("idna").decode("ascii").lower()
        ipaddress.ip_address(host)
    except (UnicodeError, ValueError):
        pass
    else:
        raise ValueError("IP literals are not allowed")
    if len(host) > 253 or any(not _HOST_LABEL.fullmatch(label) for label in host.split(".")):
        raise ValueError("invalid host")
    return host


def validate_allowlist(entries):
    if not isinstance(entries, list) or not entries or len(entries) > 100:
        raise ValueError("network allowlist must be a nonempty hostname list")
    hosts = tuple(_canonical_host(item) for item in entries)
    if len(set(hosts)) != len(hosts):
        raise ValueError("duplicate allowlist host")
    return frozenset(hosts)


def authorize_request(method, target, headers, allowed_hosts):
    """Return (host, port, path) only for allowed CONNECT or HTTP GET requests."""
    if not isinstance(method, str) or not isinstance(target, str):
        raise ValueError("invalid proxy request")
    if method == "CONNECT":
        parsed = urlsplit("//" + target)
        if parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise ValueError("invalid CONNECT authority")
        host = _canonical_host(parsed.hostname)
        port = parsed.port or 443
        if port != 443:
            raise ValueError("CONNECT port denied")
        return _authorize_host(host, port, allowed_hosts), port, ""
    if method != "GET":
        raise ValueError("proxy method denied")

    parsed = urlsplit(target)
    if (
        parsed.scheme != "http" or not parsed.netloc or parsed.username is not None
        or parsed.password is not None or parsed.fragment
    ):
        raise ValueError("invalid GET target")
    host = _canonical_host(parsed.hostname)
    port = parsed.port or 80
    if port != 80:
        raise ValueError("GET port denied")
    authority = headers.get("host")
    if not isinstance(authority, str):
        raise ValueError("missing Host header")
    host_header = urlsplit("//" + authority)
    if (
        host_header.username is not None or host_header.password is not None
        or _canonical_host(host_header.hostname) != host
        or (host_header.port not in (None, 80))
    ):
        raise ValueError("Host header mismatch")
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    return _authorize_host(host, port, allowed_hosts), port, path


def _authorize_host(host, port, allowed_hosts):
    canonical = _canonical_host(host)
    if canonical not in allowed_hosts:
        raise ValueError("host denied")
    return canonical


def _resolve_public(host, port):
    results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not results:
        raise OSError("host resolution failed")
    addresses = []
    for family, socktype, protocol, _, sockaddr in results:
        address = ipaddress.ip_address(sockaddr[0])
        if not address.is_global:
            raise OSError("nonpublic address denied")
        addresses.append((family, socktype, protocol, sockaddr))
    return addresses


def _client_hello_sni(message):
    def take_u16(data, offset):
        if offset + 2 > len(data):
            raise ValueError("truncated TLS client hello")
        return int.from_bytes(data[offset:offset + 2], "big"), offset + 2

    if len(message) < 4 or message[0] != 1:
        raise ValueError("TLS client hello required")
    length = int.from_bytes(message[1:4], "big")
    if length > _MAX_CLIENT_HELLO_BYTES or len(message) < length + 4:
        raise ValueError("invalid TLS client hello")
    body = message[4:4 + length]
    if len(body) < 34:
        raise ValueError("truncated TLS client hello")
    offset = 34
    if offset >= len(body):
        raise ValueError("truncated TLS client hello")
    session_length = body[offset]
    offset += 1 + session_length
    cipher_length, offset = take_u16(body, offset)
    offset += cipher_length
    if offset >= len(body):
        raise ValueError("truncated TLS client hello")
    compression_length = body[offset]
    offset += 1 + compression_length
    if offset == len(body):
        raise ValueError("TLS SNI required")
    extension_length, offset = take_u16(body, offset)
    if offset + extension_length != len(body):
        raise ValueError("invalid TLS extensions")
    end = offset + extension_length
    names = []
    while offset < end:
        extension_type, offset = take_u16(body, offset)
        size, offset = take_u16(body, offset)
        extension_end = offset + size
        if extension_end > end:
            raise ValueError("invalid TLS extension")
        if extension_type == 0xFE0D:
            raise ValueError("encrypted TLS client hello is not allowed")
        if extension_type == 0:
            list_size, name_offset = take_u16(body, offset)
            if name_offset + list_size != extension_end:
                raise ValueError("invalid TLS server name list")
            while name_offset < extension_end:
                if name_offset + 3 > extension_end:
                    raise ValueError("invalid TLS server name")
                name_type = body[name_offset]
                name_size, name_offset = take_u16(body, name_offset + 1)
                name_end = name_offset + name_size
                if name_end > extension_end:
                    raise ValueError("invalid TLS server name")
                if name_type == 0:
                    names.append(_canonical_host(body[name_offset:name_end].decode("ascii")))
                name_offset = name_end
        offset = extension_end
    if len(names) != 1:
        raise ValueError("exactly one TLS server name required")
    return names[0]


def _receive_client_hello(connection):
    deadline = time.monotonic() + 10

    def receive_exact(size):
        data = bytearray()
        while len(data) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("TLS client hello timed out")
            connection.settimeout(min(remaining, 10))
            chunk = connection.recv(size - len(data))
            if not chunk:
                raise OSError("truncated TLS client hello")
            data.extend(chunk)
        return bytes(data)

    records = []
    handshake = bytearray()
    total = 0
    while len(handshake) < _MAX_CLIENT_HELLO_BYTES + 4 and len(records) < _MAX_TLS_RECORDS:
        header = receive_exact(5)
        record_type, major, _, size = (
            header[0], header[1], header[2], int.from_bytes(header[3:5], "big")
        )
        if record_type != 22 or major != 3 or size > 16384:
            raise ValueError("TLS client hello required")
        total += 5 + size
        if total > _MAX_CLIENT_HELLO_BYTES + _MAX_TLS_RECORDS * 5:
            raise ValueError("TLS client hello too large")
        payload = receive_exact(size)
        records.append(header + payload)
        handshake.extend(payload)
        if len(handshake) >= 4:
            message_size = int.from_bytes(handshake[1:4], "big") + 4
            if message_size > _MAX_CLIENT_HELLO_BYTES + 4:
                raise ValueError("TLS client hello too large")
            if len(handshake) >= message_size:
                return _client_hello_sni(handshake[:message_size]), b"".join(records)
    raise ValueError("TLS client hello too large")


def _receive_allowed_client_hello(connection, host):
    sni, initial_data = _receive_client_hello(connection)
    if sni != host:
        raise ValueError("TLS server name mismatch")
    return initial_data


class _ProxyHandler(socketserver.StreamRequestHandler):
    rbufsize = 0
    wbufsize = 0

    def _headers(self):
        headers = {}
        total = 0
        while True:
            line = self.rfile.readline(_MAX_HEADER_BYTES + 1)
            total += len(line)
            if total > _MAX_HEADER_BYTES or not line.endswith(b"\n"):
                raise ValueError("invalid proxy headers")
            if line in (b"\r\n", b"\n"):
                return headers
            name, separator, value = line.partition(b":")
            if not separator:
                raise ValueError("invalid proxy header")
            key = name.decode("ascii").strip().lower()
            value = value.decode("latin-1").strip()
            if not key or key in headers or key in ("transfer-encoding",):
                raise ValueError("duplicate or unsupported proxy header")
            if key == "content-length" and value != "0":
                raise ValueError("request bodies are denied")
            headers[key] = value

    def handle(self):
        upstream = None
        tunnel_started = False
        try:
            self.connection.settimeout(10)
            request_line = self.rfile.readline(_MAX_HEADER_BYTES + 1)
            if len(request_line) > _MAX_HEADER_BYTES:
                raise ValueError("proxy request too large")
            parts = request_line.decode("ascii").strip().split()
            if len(parts) != 3 or parts[2] not in ("HTTP/1.0", "HTTP/1.1"):
                raise ValueError("invalid proxy request")
            method, target, _ = parts
            headers = self._headers()
            host, port, path = authorize_request(
                method, target, headers, self.server.allowed_hosts,
            )
            addresses = _resolve_public(host, port)
            last_error = None
            for family, socktype, protocol, address in addresses:
                try:
                    upstream = socket.socket(family, socktype, protocol)
                    upstream.settimeout(10)
                    upstream.connect(address)
                    break
                except OSError as exc:
                    last_error = exc
                    if upstream is not None:
                        upstream.close()
                        upstream = None
            if upstream is None:
                raise last_error or OSError("upstream connection failed")
            if method == "CONNECT":
                self.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                tunnel_started = True
                initial_data = _receive_allowed_client_hello(self.connection, host)
                self._tunnel(upstream, initial_data)
            else:
                upstream.sendall(
                    ("GET %s HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n"
                     % (path, host)).encode("ascii")
                )
                self._copy_response(upstream)
        except (OSError, UnicodeError, ValueError, OverflowError):
            if not tunnel_started:
                try:
                    self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                except OSError:
                    pass
        finally:
            if upstream is not None:
                upstream.close()

    def _tunnel(self, upstream, initial_data):
        sockets = (self.connection, upstream)
        transferred = len(initial_data)
        upstream.sendall(initial_data)
        while transferred < _MAX_TRANSFER_BYTES:
            readable, _, _ = select.select(sockets, (), (), 20)
            if not readable:
                return
            for source in readable:
                data = source.recv(min(65536, _MAX_TRANSFER_BYTES - transferred))
                if not data:
                    return
                destination = upstream if source is self.connection else self.connection
                destination.sendall(data)
                transferred += len(data)

    def _copy_response(self, upstream):
        transferred = 0
        while transferred < _MAX_TRANSFER_BYTES:
            data = upstream.recv(min(65536, _MAX_TRANSFER_BYTES - transferred))
            if not data:
                return
            self.wfile.write(data)
            transferred += len(data)
        raise OSError("proxy response too large")


class _ProxyServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, address, allowed_hosts):
        self.allowed_hosts = allowed_hosts
        super().__init__(address, _ProxyHandler)


def serve(allowlist_path):
    import json

    with open(allowlist_path, encoding="utf-8") as handle:
        allowlist = validate_allowlist(json.load(handle))
    with _ProxyServer(("0.0.0.0", 3128), allowlist) as server:
        server.serve_forever()


if __name__ == "__main__":
    import sys

    serve(sys.argv[1])
