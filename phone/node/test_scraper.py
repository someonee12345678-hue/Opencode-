import io
import ipaddress
import socket
import threading
from types import SimpleNamespace
from unittest.mock import patch

import pytest

import phone.node.scraper as scraper

PUBLIC_ADDRESS = str(ipaddress.IPv4Address(1 << 24))
PRIVATE_ADDRESS = str(ipaddress.IPv4Address((127 << 24) + 1))


@pytest.fixture(autouse=True)
def inject_fake_clients(monkeypatch):
    """Keep the production client non-injectable; substitute it in tests."""
    scrape = scraper.scrape

    def call(*args, client=None, **kwargs):
        if client is None:
            return scrape(*args, **kwargs)
        with patch.object(scraper, "_create_client", return_value=client):
            return scrape(*args, **kwargs)

    monkeypatch.setattr(scraper, "scrape", call)


class FakeResponse:
    def __init__(self, status=200, content=b"<html><body>Article</body></html>", headers=None):
        self.status_code = status
        self.headers = headers or {"content-type": "text/html"}
        self.content = content
        self.status = status

    def iter_bytes(self):
        yield self.content


class FakeStreamContext:
    def __init__(self, response):
        self.response = response

    def __enter__(self):
        return self.response

    def __exit__(self, *args):
        return False


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def stream(self, method, url, follow_redirects=False):
        self.requests.append((method, url, follow_redirects))
        return FakeStreamContext(self.responses.pop(0))

    def close(self):
        pass


def public_resolver(host, port, family, kind):
    assert (port, family, kind) == (443, socket.AF_UNSPEC, socket.SOCK_STREAM)
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_ADDRESS, 0))]


def fast_clock():
    return 10_000.0


def test_default_user_agent_is_neutral():
    assert scraper.DEFAULT_USER_AGENT == "PhoneNodeScraper/1.0 (+public allowlisted access)"


def test_allowlist_https_credentials_ports_and_redirects():
    client = FakeClient([FakeResponse(404)])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape("http://example.com/a", sites={"example.com": 0.1},
                       client=client, resolver=public_resolver)
    assert exc.value.code == "invalid_url"
    assert scraper._validate_url("https://example.com/a", {"example.com": 1})[1] == "example.com"
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape("******example.com/a", sites={"example.com": 1})
    assert exc.value.code == "invalid_url"
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape("https://example.com:8443/a", sites={"example.com": 1})
    assert exc.value.code == "invalid_url"


def test_exact_allowlist_and_private_addresses():
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape("https://sub.example.com/a", sites={"example.com": 1})
    assert exc.value.code == "host_not_allowed"

    def private_resolver(host, port, family, kind):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PRIVATE_ADDRESS, 0))]

    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape("https://example.com/a", sites={"example.com": 1},
                       resolver=private_resolver)
    assert exc.value.code == "private_address"


def test_robots_failure_closed_and_rate_limit_every_request(monkeypatch):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    robots = FakeResponse(503)
    client = FakeClient([robots])
    calls = []
    clock_values = iter([0.0, 0.0, 0.0])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 2},
            client=client, resolver=public_resolver,
            clock=lambda: next(clock_values),
            sleep=lambda seconds: calls.append(seconds),
        )
    assert exc.value.code == "robots_disallowed"
    assert len(client.requests) == 1


def test_robots_allow_then_page(monkeypatch):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    robots = FakeResponse(200, b"User-agent: *\nAllow: /a\nCrawl-delay: 3\n")
    page = FakeResponse(200, b"<html><body><article>Safe text</article></body></html>")
    client = FakeClient([robots, page])
    now = [100.0]
    sleeps = []

    trafi = pytest.importorskip("trafilatura")
    old_extract = trafi.extract
    trafi.extract = lambda *args, **kwargs: "Safe text"
    try:
        result = scraper.scrape(
            "https://example.com/a", sites={"example.com": 1},
            client=client, resolver=public_resolver,
            clock=lambda: now[0],
            sleep=lambda seconds: (sleeps.append(seconds), now.__setitem__(0, now[0] + seconds)),
        )
    finally:
        trafi.extract = old_extract

    assert result["text"] == "Safe text"
    assert result["status_code"] == 200
    assert [item[1] for item in client.requests] == [
        "https://example.com/robots.txt", "https://example.com/a",
    ]
    assert sleeps and min(sleeps) >= 1


@pytest.mark.parametrize("status", [401, 403, 429, 502, 503, 504])
def test_blocked_and_error_statuses(status):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    client = FakeClient([
        FakeResponse(200, b"User-agent: *\nAllow: /\n"),
        FakeResponse(status),
    ])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 0.01},
            client=client, resolver=public_resolver,
            clock=fast_clock, sleep=lambda seconds: None,
        )
    assert exc.value.code in {
        "access_blocked", "rate_limited", "temporarily_unavailable",
    }


def test_redirect_response_is_never_followed():
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    client = FakeClient([
        FakeResponse(200, b"User-agent: *\nAllow: /\n"),
        FakeResponse(302, b"", {"location": "https://evil.example/a"}),
    ])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 0.01},
            client=client, resolver=public_resolver,
            clock=fast_clock, sleep=lambda seconds: None,
        )
    assert exc.value.code == "redirect_blocked"


def test_response_limit_bot_check_and_no_body_in_error():
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    client = FakeClient([
        FakeResponse(200, b"User-agent: *\nAllow: /\n"),
        FakeResponse(200, b"x" * 100),
    ])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 0.01},
            max_bytes=10, client=client, resolver=public_resolver,
            clock=fast_clock, sleep=lambda seconds: None,
        )
    assert exc.value.code == "response_too_large"
    assert "x" * 100 not in str(exc.value)

    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    client = FakeClient([
        FakeResponse(200, b"User-agent: *\nAllow: /\n"),
        FakeResponse(200, b"<html><body>checking your browser Cloudflare</body></html>"),
    ])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 0.01},
            client=client, resolver=public_resolver,
            clock=fast_clock, sleep=lambda seconds: None,
        )
    assert exc.value.code == "bot_check"


def test_disallowed_specific_path_uses_cached_parser(monkeypatch):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    trafi = pytest.importorskip("trafilatura")
    old_extract = trafi.extract
    trafi.extract = lambda *args, **kwargs: "Allowed text"
    try:
        client = FakeClient([
            FakeResponse(200, b"User-agent: *\nDisallow: /private\nAllow: /\n"),
            FakeResponse(200, b"<html><body>Allowed text</body></html>"),
        ])
        public = scraper.scrape(
            "https://example.com/public", sites={"example.com": 0.01},
            client=client, resolver=public_resolver,
            clock=fast_clock, sleep=lambda seconds: None,
        )
        assert public["text"] == "Allowed text"

        private = FakeClient([])
        with pytest.raises(scraper.ScrapeError) as exc:
            scraper.scrape(
                "https://example.com/private", sites={"example.com": 0.01},
                client=private, resolver=public_resolver,
                clock=fast_clock, sleep=lambda seconds: None,
            )
        assert exc.value.code == "robots_disallowed"
        assert private.requests == []
    finally:
        trafi.extract = old_extract


def test_eligibility_check_stops_before_request(monkeypatch):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    states = iter([True, True, True, False])
    client = FakeClient([FakeResponse(200, b"User-agent: *\nAllow: /\n")])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 0.01},
            client=client, resolver=public_resolver,
            clock=fast_clock, sleep=lambda seconds: None,
            check=lambda: next(states, False),
        )
    assert exc.value.code == "ineligible"


def test_success_output_limit_fails_without_truncation(monkeypatch):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    trafi = pytest.importorskip("trafilatura")
    old_extract = trafi.extract
    trafi.extract = lambda *args, **kwargs: "x" * 25_000
    try:
        client = FakeClient([
            FakeResponse(200, b"User-agent: *\nAllow: /\n"),
            FakeResponse(200, b"<html><body>Long</body></html>"),
        ])
        with pytest.raises(scraper.ScrapeError) as exc:
            scraper.scrape(
                "https://example.com/a", sites={"example.com": 0.01},
                client=client, resolver=public_resolver,
                clock=fast_clock, sleep=lambda seconds: None,
            )
        assert exc.value.code == "success_too_large"
    finally:
        trafi.extract = old_extract


@pytest.mark.parametrize("cached_robots", [False, True])
def test_rebinding_to_private_address_never_connects(monkeypatch, cached_robots):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    if cached_robots:
        parser = scraper.RobotFileParser()
        parser.parse(["User-agent: *", "Allow: /"])
        scraper._ROBOTS_CACHE["example.com"] = (fast_clock(), parser, 0.01)
    resolutions = iter([PUBLIC_ADDRESS, PRIVATE_ADDRESS])

    def resolver(host, port, family, kind):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (next(resolutions), 0))]

    def no_socket(*args, **kwargs):
        pytest.fail("A private DNS answer must not be connected")

    monkeypatch.setattr(socket, "socket", no_socket)
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 0.01},
            resolver=resolver, clock=fast_clock, sleep=lambda seconds: None,
        )
    assert exc.value.code == ("private_address" if cached_robots else "robots_disallowed")


def test_connections_use_pinned_ip_with_original_hostname_tls_and_host(monkeypatch):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    trafi = pytest.importorskip("trafilatura")
    monkeypatch.setattr(trafi, "extract", lambda *args, **kwargs: "Extracted")
    destinations = []
    server_names = []
    requests = []
    answers = iter([b"User-agent: *\nAllow: /\n", b"<html>Article</html>"])
    resolutions = []

    def resolver(host, port, family, kind):
        resolutions.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (PUBLIC_ADDRESS, 0))]

    class Socket:
        def __init__(self, family, kind):
            assert family == socket.AF_INET
            self.sent = bytearray()
            self.body = next(answers)

        def settimeout(self, value):
            pass

        def connect(self, address):
            destinations.append(address)

        def sendall(self, data):
            self.sent.extend(data)

        def makefile(self, mode):
            requests.append(bytes(self.sent))
            return io.BytesIO(
                b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: "
                + str(len(self.body)).encode() + b"\r\n\r\n" + self.body
            )

        def close(self):
            pass

    class TLS:
        def wrap_socket(self, sock, *, server_hostname):
            server_names.append(server_hostname)
            return sock

    monkeypatch.setattr(socket, "socket", Socket)
    monkeypatch.setattr(scraper.ssl, "create_default_context", TLS)
    result = scraper.scrape(
        "https://example.com/a", sites={"example.com": 0.01},
        resolver=resolver, clock=fast_clock, sleep=lambda seconds: None,
    )
    assert result["text"] == "Extracted"
    assert destinations == [(PUBLIC_ADDRESS, 443)] * 2
    assert server_names == ["example.com"] * 2
    assert b"host: example.com\r\n" in requests[0].lower()
    assert b"host: example.com\r\n" in requests[1].lower()
    assert len(resolutions) == 4


def test_pinned_transport_uses_verified_system_tls(monkeypatch):
    httpx = pytest.importorskip("httpx")
    contexts = []
    real_factory = scraper.ssl.create_default_context

    def factory():
        context = real_factory()
        contexts.append(context)
        return context

    monkeypatch.setattr(scraper.ssl, "create_default_context", factory)
    client = scraper._create_client(httpx, public_resolver, 10, "test-crawler")
    try:
        assert contexts[0].check_hostname
        assert contexts[0].verify_mode == scraper.ssl.CERT_REQUIRED
    finally:
        client.close()


@pytest.mark.parametrize("delay", ["61", "9999999999999999999999999", "NaN", "61 # comment"])
def test_unsafe_robots_delay_fails_closed(delay):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    client = FakeClient([FakeResponse(
        200, ("User-agent: *\nAllow: /\nCrawl-delay: " + delay + "\n").encode()
    )])
    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 1},
            client=client, resolver=public_resolver,
            clock=fast_clock, sleep=lambda seconds: None,
        )
    assert exc.value.code == "robots_delay_invalid"
    assert len(client.requests) == 1


def test_eligibility_loss_interrupts_long_robots_wait():
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    client = FakeClient([FakeResponse(
        200, b"User-agent: *\nAllow: /\nCrawl-delay: 12\n"
    )])
    eligible = [True]
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        eligible[0] = False

    with pytest.raises(scraper.ScrapeError) as exc:
        scraper.scrape(
            "https://example.com/a", sites={"example.com": 1},
            client=client, resolver=public_resolver, clock=fast_clock,
            sleep=sleep, check=lambda: eligible[0],
        )
    assert exc.value.code == "ineligible"
    assert waits == [5]
    assert len(client.requests) == 1


def test_robots_delay_limit_waits_in_short_chunks(monkeypatch):
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    trafi = pytest.importorskip("trafilatura")
    monkeypatch.setattr(trafi, "extract", lambda *args, **kwargs: "Extracted")
    client = FakeClient([
        FakeResponse(200, b"User-agent: *\nAllow: /\nCrawl-delay: 60\n"),
        FakeResponse(200, b"<html>Article</html>"),
    ])
    now = [100.0]
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    result = scraper.scrape(
        "https://example.com/a", sites={"example.com": 1},
        client=client, resolver=public_resolver, clock=lambda: now[0],
        sleep=sleep, check=lambda: True,
    )
    assert result["text"] == "Extracted"
    assert sum(waits) == 60
    assert all(seconds <= 5 for seconds in waits)


def test_hung_resolver_times_out_without_fetching():
    scraper._ROBOTS_CACHE.clear()
    scraper._REQUEST_TIMES.clear()
    release = threading.Event()
    done = threading.Event()
    client = FakeClient([])

    def resolver(host, port, family, kind):
        try:
            release.wait()
            return public_resolver(host, port, family, kind)
        finally:
            done.set()

    try:
        with pytest.raises(scraper.ScrapeError) as exc:
            scraper.scrape(
                "https://example.com/a", sites={"example.com": 1},
                client=client, resolver=resolver, timeout_s=0.05,
            )
        assert exc.value.code == "dns_timeout"
        assert not client.requests
    finally:
        release.set()
        assert done.wait(2)
