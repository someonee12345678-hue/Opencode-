import ctypes.util
import os
import shutil
import socket
import subprocess
import sys
from types import SimpleNamespace

import pytest

from factory.adapters.sandbox import Sandbox
from factory.adapters import egress_proxy


def test_nonempty_allowlist_fails_closed_without_docker(tmp_path, monkeypatch):
    marker = tmp_path / "ran"
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: None)
    sandbox = Sandbox(True, 5, 128, ["example.com"])
    result = sandbox.run_checks("open(%r, 'w').close()" % str(marker))
    assert not result["ok"]
    assert "Docker" in result["error"]
    assert not marker.exists()


def test_docker_allowlist_checks_use_internal_candidate_network(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: "/usr/bin/docker")

    def run(args, **kwargs):
        calls.append((args, kwargs))
        if args[1:3] == ["run", "--detach"]:
            allowlist_mount = next(arg for arg in args if "dst=/allowlist.json" in arg)
            allowlist_path = allowlist_mount.split("src=", 1)[1].split(",dst=", 1)[0]
            assert open(allowlist_path, encoding="utf-8").read() == '["example.com"]'
        assert kwargs["env"] == {"PATH": os.environ.get("PATH", os.defpath)}
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr("factory.adapters.sandbox.subprocess.run", run)
    image = "python:3.12-alpine@sha256:" + "a" * 64
    sandbox = Sandbox(True, 5, 128, ["example.com"], image)
    result = sandbox.run_checks(
        "def solved(): return 1",
        [[sys.executable, "-c", "import sys; assert sys.stdin.read()"]],
    )
    assert result == {"ok": True, "error": ""}
    commands = [call[0] for call in calls]
    assert any(command[:4] == ["docker", "network", "create", "--internal"]
               for command in commands)
    network = next(command for command in commands if command[:4] == [
        "docker", "network", "create", "--internal",
    ])
    assert "com.docker.network.bridge.gateway_mode_ipv4=isolated" in network
    candidate = next(command for command in commands if command[:2] == ["docker", "run"]
                     and "--network" in command and "--detach" not in command)
    assert "--cap-drop" in candidate and "ALL" in candidate
    assert "--read-only" in candidate and "--pids-limit" in candidate
    assert "--env" in candidate and "HTTP_PROXY=http://egress:3128" in candidate
    assert not any(arg in ("-p", "--publish", "/var/run/docker.sock") for arg in candidate)
    assert calls[-2][0][:3] == ["docker", "network", "rm"] or calls[-1][0][:3] == [
        "docker", "network", "rm"
    ]


def test_docker_failure_never_falls_back_to_host_execution(tmp_path, monkeypatch):
    marker = tmp_path / "ran"
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: "/usr/bin/docker")
    calls = []

    def unavailable(args, **kwargs):
        calls.append(args)
        raise OSError("docker daemon unavailable")

    monkeypatch.setattr("factory.adapters.sandbox.subprocess.run", unavailable)
    image = "python:3.12-alpine@sha256:" + "a" * 64
    result = Sandbox(True, 5, 128, ["example.com"], image).run_checks(
        "open(%r, 'w').close()\ndef solved(): return 1" % str(marker)
    )
    assert not result["ok"]
    assert not marker.exists()
    assert calls == [["docker", "info", "--format", "{{.ServerVersion}}"]]


def test_egress_proxy_allows_only_listed_connect_and_get_hosts():
    allowlist = egress_proxy.validate_allowlist(["example.com"])
    assert egress_proxy.authorize_request(
        "CONNECT", "example.com:443", {}, allowlist,
    ) == ("example.com", 443, "")
    assert egress_proxy.authorize_request(
        "GET", "http://example.com/path?q=1", {"host": "example.com"}, allowlist,
    ) == ("example.com", 80, "/path?q=1")
    for method, target, headers in [
        ("CONNECT", "other.example:443", {}),
        ("CONNECT", "example.com:444", {}),
        ("POST", "http://example.com/", {"host": "example.com"}),
        ("GET", "https://example.com/", {"host": "example.com"}),
        ("GET", "http://other.example/", {"host": "other.example"}),
        ("GET", "http://example.com/", {"host": "other.example"}),
    ]:
        with pytest.raises(ValueError):
            egress_proxy.authorize_request(method, target, headers, allowlist)


def _client_hello(host, extra_extensions=b""):
    encoded_host = host.encode("ascii")
    server_name = b"\x00" + len(encoded_host).to_bytes(2, "big") + encoded_host
    names = len(server_name).to_bytes(2, "big") + server_name
    extension = b"\x00\x00" + len(names).to_bytes(2, "big") + names
    extension_data = extension + extra_extensions
    extensions = len(extension_data).to_bytes(2, "big") + extension_data
    body = (
        b"\x03\x03" + (b"x" * 32) + b"\x00"
        + b"\x00\x02\x13\x01" + b"\x01\x00" + extensions
    )
    handshake = b"\x01" + len(body).to_bytes(3, "big") + body
    return b"\x16\x03\x01" + len(handshake).to_bytes(2, "big") + handshake


def test_tls_connect_sni_must_match_allowed_authority():
    assert egress_proxy._client_hello_sni(_client_hello("example.com")[5:]) == "example.com"
    client, proxy = socket.socketpair()
    try:
        allowed_hello = _client_hello("example.com")
        client.sendall(allowed_hello)
        assert egress_proxy._receive_allowed_client_hello(proxy, "example.com") == allowed_hello
    finally:
        client.close()
        proxy.close()

    client, proxy = socket.socketpair()
    try:
        client.sendall(_client_hello("other.example"))
        with pytest.raises(ValueError, match="server name mismatch"):
            egress_proxy._receive_allowed_client_hello(proxy, "example.com")
    finally:
        client.close()
        proxy.close()

    no_sni = b"\x03\x03" + b"x" * 32 + b"\x00\x00\x02\x13\x01\x01\x00"
    message = b"\x01" + len(no_sni).to_bytes(3, "big") + no_sni
    with pytest.raises(ValueError, match="SNI required"):
        egress_proxy._client_hello_sni(message)
    with pytest.raises(ValueError, match="encrypted TLS"):
        egress_proxy._client_hello_sni(
            _client_hello("example.com", b"\xfe\x0d\x00\x00")[5:],
        )


@pytest.mark.parametrize("host", ["*.example.com", "https://example.com", "127.0.0.1"])
def test_egress_allowlist_rejects_noncanonical_hosts(host):
    with pytest.raises(ValueError):
        egress_proxy.validate_allowlist([host])


def test_proxy_refuses_private_dns_results(monkeypatch):
    monkeypatch.setattr(
        egress_proxy.socket, "getaddrinfo",
        lambda *_args, **_kwargs: [
            (egress_proxy.socket.AF_INET, egress_proxy.socket.SOCK_STREAM, 6, "",
             ("127.0.0.1", 443)),
        ],
    )
    with pytest.raises(OSError, match="nonpublic"):
        egress_proxy._resolve_public("example.com", 443)


def test_isolation_failure_never_executes(tmp_path, monkeypatch):
    marker = tmp_path / "ran"
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: "/bin/false")
    result = Sandbox(True, 5, 128).run_checks(
        "open(%r, 'w').close()\ndef solved(): return 1" % str(marker)
    )
    assert not result["ok"]
    assert not marker.exists()


@pytest.mark.skipif(
    sys.platform != "linux" or not ctypes.util.find_library("seccomp"),
    reason="requires Linux seccomp",
)
def test_real_candidate_checks_and_socket_filter(tmp_path, monkeypatch):
    # Test the seccomp layer and commands even when CI disallows namespaces.
    # Production still invokes real unshare; this test does not prove it works.
    wrapper = tmp_path / "namespace-test-wrapper"
    wrapper.write_text(
        "#!" + sys.executable + "\n"
        "import os,sys\n"
        "os.execvp(sys.argv[5], sys.argv[5:])\n"
    )
    wrapper.chmod(0o755)
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: str(wrapper))
    sandbox = Sandbox(True, 5, 128)
    marker = tmp_path / "checked"
    code = (
        "import socket\n"
        "try:\n"
        "    socket.socket()\n"
        "except PermissionError:\n"
        "    pass\n"
        "else:\n"
        "    raise AssertionError('socket allowed')\n"
        "def solved(): return 1\n"
    )
    check = [
        sys.executable, "-c",
        "import pathlib,sys; assert 'def solved' in sys.stdin.read(); "
        "pathlib.Path(sys.argv[1]).touch()", str(marker),
    ]
    assert sandbox.run_checks(code, [check])["ok"]
    assert marker.exists()
    assert not sandbox.run_checks(code, [[sys.executable, "-c", "raise SystemExit(1)"]])["ok"]


@pytest.mark.skipif(
    sys.platform != "linux" or not ctypes.util.find_library("seccomp"),
    reason="requires Linux seccomp",
)
def test_pipeline_repairs_real_owner_check_before_next_step(pipeline, tmp_path, monkeypatch):
    wrapper = tmp_path / "namespace-test-wrapper"
    wrapper.write_text(
        "#!" + sys.executable + "\n"
        "import os,sys\n"
        "os.execvp(sys.argv[5], sys.argv[5:])\n"
    )
    wrapper.chmod(0o755)
    monkeypatch.setattr("factory.adapters.sandbox.shutil.which", lambda _: str(wrapper))
    pipeline._sandbox = Sandbox(True, 5, 128)
    pipeline._step_checks = [[
        sys.executable, "-c",
        "import sys; assert 'return 42' in sys.stdin.read()",
    ]]

    class Bot:
        def __init__(self):
            self.steps = []

        def complete(self, prompt):
            if prompt.startswith("Plan"):
                return "plan"
            if prompt.startswith("Fix this"):
                return "fix"
            self.steps.append(prompt)
            if "Step 1:" in prompt and "fingerprint" not in prompt:
                return "def solved(): return 0"
            return "def solved(): return 42"

    bot = Bot()
    pipeline._chatbot = bot
    result = pipeline.run({"id": "real-check", "text": "job", "steps": ["one", "two"]})
    assert result["status"] == "packaged"
    assert len(bot.steps) == 3
    assert "Step 1:" in bot.steps[0] and "Step 1:" in bot.steps[1]
    assert "Step 2:" in bot.steps[2]


def test_invalid_check_is_refused():
    sandbox = Sandbox(False, 5, 128)
    assert not sandbox.run_checks("def solved(): return 1", ["echo unsafe"])["ok"]


@pytest.mark.skipif(sys.platform != "linux", reason="requires Linux")
def test_real_namespace_with_socket_denial():
    unshare = shutil.which("unshare")
    if not unshare or not ctypes.util.find_library("seccomp"):
        pytest.skip("isolation tools unavailable")
    probe = subprocess.run(
        [unshare, "--user", "--map-root-user", "--net", "--", "true"],
        capture_output=True, timeout=5,
    )
    if probe.returncode:
        pytest.skip("user/network namespaces unavailable")
    code = (
        "import socket\n"
        "try: socket.socket()\n"
        "except PermissionError: pass\n"
        "else: raise AssertionError('socket allowed')\n"
        "def solved(): return 1\n"
    )
    result = Sandbox(True, 5, 128).run_checks(
        code, [[sys.executable, "-c", "import sys; assert 'solved' in sys.stdin.read()"]]
    )
    assert result["ok"]
