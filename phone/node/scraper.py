"""Polite, allowlisted public-page scraper for the phone node.

Only public HTTPS pages on explicitly configured hosts may be fetched.
The module intentionally performs no JavaScript rendering or bot-workaround.
"""

from dataclasses import dataclass
import http.client
import ipaddress
import json
import math
import re
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser


DEFAULT_TIMEOUT_S = 10.0
DEFAULT_MAX_BYTES = 2_000_000
DEFAULT_USER_AGENT = "MicahPhoneScraper/1.0 (+public allowlisted access)"
DEFAULT_DELAY_S = 2.0
SUCCESS_MAX_UTF8_BYTES = 24_000


class ScrapeError(Exception):
    """A safe, public error that contains no response body or credential."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class SitePolicy:
    """Allowlist policy for one exact hostname."""

    host: str
    delay_s: float = DEFAULT_DELAY_S


def _policy_for(host, policy):
    if isinstance(policy, SitePolicy):
        delay = policy.delay_s
    elif isinstance(policy, bool):
        raise ScrapeError("invalid_config", "A site policy must be a host mapping")
    elif isinstance(policy, (int, float)):
        delay = float(policy)
    elif isinstance(policy, dict):
        delay = policy.get(
            "delay_s",
            policy.get("delay", policy.get("rate_delay", policy.get("crawl_delay"))),
        )
        if delay is None:
            delay = DEFAULT_DELAY_S
    else:
        raise ScrapeError("invalid_config", "A site policy must be a delay or mapping")
    if isinstance(delay, bool) or not isinstance(delay, (int, float)) or not 0 < delay <= 60:
        raise ScrapeError("invalid_config", "The per-site delay must be greater than zero and at most 60 seconds")
    return delay


def _site_policies(sites):
    if not isinstance(sites, (dict, list, tuple, set)):
        raise ScrapeError("invalid_config", "sites must be an allowlist")
    if isinstance(sites, dict):
        entries = sites.items()
    else:
        entries = ((host, DEFAULT_DELAY_S) for host in sites)

    result = {}
    for host, policy in entries:
        if not isinstance(host, str) or not host:
            raise ScrapeError("invalid_config", "An allowlist host is invalid")
        host = host.lower()
        if host.endswith(".") or host != host.strip().lower():
            raise ScrapeError("invalid_config", "Use exact, normalized hostnames")
        if ":" in host or "/" in host or "@" in host or any(c.isspace() for c in host):
            raise ScrapeError("invalid_config", "Use exact hostnames, not URLs")
        try:
            host = host.encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise ScrapeError("invalid_config", "An allowlist host is invalid")
        result[host] = _policy_for(host, policy)
    return result


def _is_private_ip(value):
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return True
    if getattr(address, "ipv4_mapped", None) is not None:
        address = address.ipv4_mapped
    return not address.is_global or address.is_multicast


def _validate_url(url, policies):
    if not isinstance(url, str) or not url:
        raise ScrapeError("invalid_url", "A valid HTTPS URL is required")
    try:
        parts = urlsplit(url)
        port = parts.port
        username = parts.username
        password = parts.password
    except (ValueError, UnicodeError):
        raise ScrapeError("invalid_url", "A valid HTTPS URL is required")
    if parts.scheme.lower() != "https":
        raise ScrapeError("invalid_url", "Only HTTPS URLs are allowed")
    if username is not None or password is not None:
        raise ScrapeError("invalid_url", "Credentials are not allowed")
    if port is not None and port != 443:
        raise ScrapeError("invalid_url", "Only the standard HTTPS port is allowed")
    if not parts.hostname:
        raise ScrapeError("invalid_url", "A valid host is required")
    host = parts.hostname.lower().rstrip(".")
    try:
        host = host.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ScrapeError("invalid_url", "A valid host is required")
    if host not in policies:
        raise ScrapeError("host_not_allowed", "Host is not in the allowlist")
    if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise ScrapeError("private_address", "Local network addresses are blocked")
    return parts, host


_DNS_SLOTS = threading.BoundedSemaphore(8)


def _resolve_public(host, resolver, timeout_s, check=None):
    _check_eligible(check)
    if ipaddress is not None:
        try:
            address = ipaddress.ip_address(host)
            if _is_private_ip(address):
                raise ScrapeError("private_address", "Private addresses are blocked")
            return [str(address)]
        except ValueError:
            pass
    if not _DNS_SLOTS.acquire(blocking=False):
        raise ScrapeError("dns_failed", "DNS resolver capacity is exhausted")
    finished = threading.Event()
    result = {}

    def resolve():
        try:
            result["answers"] = list(
                resolver(host, 443, socket.AF_UNSPEC, socket.SOCK_STREAM)
            )
        except Exception:
            pass
        finally:
            _DNS_SLOTS.release()
            finished.set()

    try:
        threading.Thread(target=resolve, daemon=True).start()
    except Exception:
        _DNS_SLOTS.release()
        raise ScrapeError("dns_failed", "The host could not be safely resolved") from None

    deadline = time.monotonic() + timeout_s
    while True:
        _check_eligible(check)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ScrapeError("dns_timeout", "DNS resolution timed out")
        complete = finished.wait(min(remaining, 5))
        _check_eligible(check)
        if complete:
            break
    answers = result.get("answers")
    addresses = set()
    for answer in answers or []:
        if isinstance(answer, str):
            addresses.add(answer)
        elif isinstance(answer, tuple) and len(answer) >= 5:
            value = answer[4][0]
            if isinstance(value, str):
                addresses.add(value)
    if not addresses:
        raise ScrapeError("dns_failed", "The host could not be safely resolved")
    for address in addresses:
        if _is_private_ip(address):
            raise ScrapeError("private_address", "Private or local addresses are blocked")
    return sorted(addresses)


def _create_client(httpx, resolver, timeout_s, user_agent, check=None):
    """Create an HTTPX client whose transport connects only to vetted IPs."""
    tls = ssl.create_default_context()

    class PinnedConnection(http.client.HTTPSConnection):
        def __init__(self, host, address):
            super().__init__(host, port=443, timeout=timeout_s, context=tls)
            self.address = ipaddress.ip_address(address)

        def connect(self):
            family = socket.AF_INET6 if self.address.version == 6 else socket.AF_INET
            sock = socket.socket(family, socket.SOCK_STREAM)
            try:
                sock.settimeout(self.timeout)
                sock.connect((str(self.address), 443))
                self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
            except BaseException:
                sock.close()
                raise

    class ResponseStream(httpx.SyncByteStream):
        def __init__(self, response, connection):
            self.response = response
            self.connection = connection

        def __iter__(self):
            while True:
                chunk = self.response.read(65536)
                if not chunk:
                    break
                yield chunk

        def close(self):
            try:
                self.response.close()
            finally:
                self.connection.close()

    class PinnedTransport(httpx.BaseTransport):
        def handle_request(self, request):
            if request.method != "GET" or request.url.scheme != "https":
                raise ScrapeError("invalid_url", "Only HTTPS GET requests are allowed")
            host = request.url.host
            addresses = _resolve_public(host, resolver, timeout_s, check)
            connection = PinnedConnection(host, addresses[0])
            try:
                target = request.url.raw_path.decode("ascii")
                headers = dict(request.headers.items())
                headers["host"] = host
                connection.request("GET", target, headers=headers)
                response = connection.getresponse()
                return httpx.Response(
                    response.status, headers=response.getheaders(),
                    stream=ResponseStream(response, connection),
                )
            except BaseException:
                connection.close()
                raise

    return httpx.Client(
        transport=PinnedTransport(), follow_redirects=False, trust_env=False,
        timeout=timeout_s,
        headers={"User-Agent": user_agent, "Accept": "text/html,*/*;q=0.2"},
    )


_REQUEST_TIMES = {}
_ROBOTS_CACHE = {}
_REQUEST_LOCK = threading.Lock()


def _check_eligible(check):
    if check is None:
        return
    try:
        eligible = check()
    except Exception:
        raise ScrapeError("ineligible", "Scraping stopped by the worker eligibility check")
    if eligible is not True:
        raise ScrapeError("ineligible", "The phone worker is no longer eligible")


def _wait_for_request(host, delay_s, clock, sleep, check):
    _check_eligible(check)
    while not _REQUEST_LOCK.acquire(timeout=5):
        _check_eligible(check)
    try:
        _check_eligible(check)
        now = clock()
        previous = _REQUEST_TIMES.get(host)
        if previous is not None:
            remaining = delay_s - (now - previous)
            while remaining > 0:
                _check_eligible(check)
                chunk = min(remaining, 5)
                sleep(chunk)
                _check_eligible(check)
                remaining -= chunk
        _REQUEST_TIMES[host] = clock()
    finally:
        _REQUEST_LOCK.release()
    _check_eligible(check)


def _bounded_stream(response, max_bytes):
    chunks = []
    total = 0
    iterator = getattr(response, "iter_bytes", None)
    if callable(iterator):
        iterable = iterator()
    else:
        content = getattr(response, "content", b"")
        if not content:
            text = getattr(response, "text", None)
            content = text.encode("utf-8", "replace") if isinstance(text, str) else b""
        iterable = (content,)
    for chunk in iterable:
        if not chunk:
            continue
        total += len(chunk)
        if total > max_bytes:
            raise ScrapeError("response_too_large", "The response is too large")
        chunks.append(chunk)
    return b"".join(chunks)


def _read_response(response, max_bytes):
    length = None
    headers = getattr(response, "headers", {}) or {}
    try:
        length = int(headers.get("content-length", ""))
    except (TypeError, ValueError):
        length = None
    if length is not None and length > max_bytes:
        raise ScrapeError("response_too_large", "The response is too large")
    return _bounded_stream(response, max_bytes)


def _status(response):
    return getattr(response, "status_code", getattr(response, "status", 0))


def _fetch(client, url, host, delay_s, timeout_s, max_bytes, clock, sleep, check=None):
    _check_eligible(check)
    _wait_for_request(host, delay_s, clock, sleep, check)
    _check_eligible(check)
    try:
        stream = getattr(client, "stream", None)
        if callable(stream):
            context = stream("GET", url, follow_redirects=False)
            entered = context.__enter__() if hasattr(context, "__enter__") else context
            try:
                response = entered
                _check_eligible(check)
                status = _status(response)
                if 300 <= status < 400:
                    raise ScrapeError("redirect_blocked", "Redirects are not followed")
                body = _read_response(response, max_bytes)
            finally:
                if hasattr(context, "__exit__"):
                    context.__exit__(None, None, None)
        else:
            response = client.get(url, follow_redirects=False)
            status = _status(response)
            if 300 <= status < 400:
                raise ScrapeError("redirect_blocked", "Redirects are not followed")
            body = _read_response(response, max_bytes)
    except ScrapeError:
        raise
    except Exception:
        raise ScrapeError("fetch_failed", "The request could not be completed safely")
    return status, response, body


def _robots_allowed(client, host, delay_s, timeout_s, max_bytes, resolver, clock, sleep, user_agent, check=None):
    now = clock()
    cached = _ROBOTS_CACHE.get(host)
    if cached and now - cached[0] < 24 * 60 * 60:
        return cached[1], max(delay_s, cached[2])

    robots_url = "https://" + host + "/robots.txt"
    _resolve_public(host, resolver, timeout_s, check)
    try:
        status, _response, body = _fetch(
            client, robots_url, host, delay_s, timeout_s,
            200_000, clock, sleep, check,
        )
    except ScrapeError as exc:
        if exc.code == "ineligible":
            raise
        if exc.code in ("redirect_blocked", "response_too_large"):
            parser = None
            crawl_delay = delay_s
        else:
            parser = None
            crawl_delay = delay_s
    else:
        if status == 404:
            parser = RobotFileParser()
            parser.set_url(robots_url)
            parser.parse([])
            crawl_delay = delay_s
        elif status == 200:
            try:
                text = body.decode("utf-8", "replace")
            except Exception:
                text = ""
            parser = RobotFileParser()
            parser.set_url(robots_url)
            parser.parse(text.splitlines())
            crawl_delay = delay_s
            for line in text.splitlines():
                match = re.match(r"^\s*crawl-delay\s*:\s*([^#]*)", line, re.I)
                if match:
                    try:
                        robots_delay = float(match.group(1).strip())
                    except ValueError:
                        raise ScrapeError("robots_delay_invalid", "The robots crawl delay is invalid") from None
                    if not math.isfinite(robots_delay) or not 0 <= robots_delay <= 60:
                        raise ScrapeError("robots_delay_invalid", "The robots crawl delay exceeds the safe limit")
                    crawl_delay = max(crawl_delay, robots_delay)
        else:
            parser = None
            crawl_delay = delay_s

    _ROBOTS_CACHE[host] = (now, parser, crawl_delay)
    return parser, crawl_delay


def scrape(
    url,
    *,
    sites,
    timeout_s=DEFAULT_TIMEOUT_S,
    max_bytes=DEFAULT_MAX_BYTES,
    user_agent=DEFAULT_USER_AGENT,
    resolver=None,
    clock=None,
    sleep=None,
    check=None,
):
    """Fetch and extract one allowlisted public HTTPS page.

    Args:
        url: Absolute HTTPS URL. A username, password, or explicit port other
            than 443 is rejected.
        sites: Mapping of exact hostnames to a numeric delay or a policy mapping
            (``{"example.com": {"delay_s": 3}}``), or an iterable of hostnames
            using the default 2-second delay.
        timeout_s: DNS and socket timeout, greater than zero and at most 120 seconds.
        max_bytes: Maximum downloaded HTML bytes, bounded to 1..20 MiB.
        user_agent: Honest crawler identity sent in the HTTP User-Agent header.
        resolver: Optional ``socket.getaddrinfo``-compatible resolver.
        clock: Optional monotonic clock, primarily for tests.
        sleep: Optional sleep function, primarily for tests.
        check: Optional no-argument eligibility callback. It is checked before
            and after waits and immediately before/after each HTTP response.
            A false or raising result raises ``ScrapeError(code="ineligible")``.

    Each robots and page connection resolves and validates all addresses, then
    connects directly to a vetted IP with TLS SNI and verification set to the
    original hostname. Environment proxies are not used. DNS lookups time out;
    stuck system resolver threads are bounded and may outlive the call.
    Robots delays over 60 seconds fail closed, and waits check eligibility at
    most five seconds apart.

    Returns:
        A dictionary containing ``url``, ``status_code``, ``title``,
        ``author``, ``published``, ``text``, and ``canonical_url``.

    Raises:
        ScrapeError: For config, network, robots, safety, redirect, or extraction
            failures. Errors use stable ``code`` values and omit response bodies.
    """
    _check_eligible(check)
    policies = _site_policies(sites)
    parts, host = _validate_url(url, policies)
    if not isinstance(user_agent, str) or not user_agent or len(user_agent) > 256:
        raise ScrapeError("invalid_config", "A valid User-Agent is required")
    try:
        timeout_s = float(timeout_s)
        max_bytes = int(max_bytes)
    except (TypeError, ValueError):
        raise ScrapeError("invalid_config", "Timeout and size limits are invalid")
    if not 0 < timeout_s <= 120:
        raise ScrapeError("invalid_config", "Timeout must be between 1 and 120 seconds")
    if not 0 < max_bytes <= 20 * 1024 * 1024:
        raise ScrapeError("invalid_config", "Fetch size must be between 1 byte and 20 MiB")

    clock = clock or time.monotonic
    sleep = sleep or time.sleep
    resolver = resolver or socket.getaddrinfo
    delay_s = policies[host]

    try:
        import httpx
    except ImportError:
        raise ScrapeError("dependency_missing", "httpx is not installed")

    try:
        client = _create_client(httpx, resolver, timeout_s, user_agent, check)
    except Exception:
        raise ScrapeError("client_failed", "The HTTP client could not be created")

    try:
        parser, crawl_delay = _robots_allowed(
            client, host, delay_s, timeout_s, max_bytes,
            resolver, clock, sleep, user_agent, check,
        )
        if parser is None:
            raise ScrapeError("robots_disallowed", "robots.txt disallows this page")
        _check_eligible(check)
        if not parser.can_fetch(user_agent, url):
            raise ScrapeError("robots_disallowed", "robots.txt disallows this page")

        _resolve_public(host, resolver, timeout_s, check)
        _check_eligible(check)
        status, response, body = _fetch(
            client, url, host, crawl_delay, timeout_s, max_bytes, clock, sleep, check,
        )
        _check_eligible(check)
        if status in (401, 403):
            raise ScrapeError("access_blocked", "The page requires access or rejects automated clients")
        if status == 429:
            raise ScrapeError("rate_limited", "The site returned HTTP 429")
        if status in (502, 503, 504):
            raise ScrapeError("temporarily_unavailable", "The site is temporarily unavailable")
        if status < 200 or status >= 300:
            raise ScrapeError("http_error", "The server returned an unsuccessful status")

        content_type = (getattr(response, "headers", {}) or {}).get("content-type", "")
        if content_type and "text/html" not in content_type.lower() and "application/xhtml" not in content_type.lower():
            raise ScrapeError("unsupported_content", "The response is not HTML")

        html = body.decode("utf-8", "replace")
        lowered = html[:100_000].lower()
        if any(marker in lowered for marker in (
            "cf-turnstile", "challenge-platform", "captcha",
            "unusual traffic", "enable javascript and cookies",
        )) or ("checking your browser" in lowered and "cloudflare" in lowered):
            raise ScrapeError("bot_check", "A bot check is present; no bypass is attempted")

        try:
            import trafilatura
            text = trafilatura.extract(
                html,
                include_comments=False,
                include_tables=True,
                output_format="txt",
            )
            title = None
            author = None
            published = None
            metadata = getattr(trafilatura, "extract_metadata", None)
            if callable(metadata):
                try:
                    data = metadata(html)
                    title = getattr(data, "title", None)
                    author = getattr(data, "author", None)
                    published = getattr(data, "date", None)
                except Exception:
                    pass
        except ImportError:
            raise ScrapeError("dependency_missing", "trafilatura is not installed")
        except Exception:
            raise ScrapeError("extraction_failed", "Main text could not be extracted safely")

        if not text:
            raise ScrapeError("empty_content", "No main text was extracted")
        result = {
            "url": url,
            "canonical_url": url,
            "status_code": status,
            "title": str(title) if title else None,
            "author": str(author) if author else None,
            "published": str(published) if published else None,
            "text": str(text),
        }
        encoded = json.dumps(
            result, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
        if len(encoded) > SUCCESS_MAX_UTF8_BYTES:
            raise ScrapeError(
                "success_too_large",
                "The success result exceeds the 24,000-byte bridge limit",
            )
        return result
    finally:
        client.close()
