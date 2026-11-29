"""Pinned inference transport; complements, but never replaces, host egress rules."""

import asyncio
import ipaddress
import socket
import ssl
from contextvars import ContextVar
from typing import TYPE_CHECKING

import httpx

from app.llm.errors import LLMError

if TYPE_CHECKING:
    from app.config import Settings
ENDPOINTS = {
    ("http", "ollama", 11434): frozenset({"172.30.20.3"}),
    ("http", "localhost", 11434): frozenset({"127.0.0.1", "::1"}),
    ("http", "127.0.0.1", 11434): frozenset({"127.0.0.1"}),
    ("http", "::1", 11434): frozenset({"::1"}),
}
PATHS = frozenset({"/api/chat", "/api/tags", "/api/show", "/api/ps"})
VLLM_ENDPOINTS = {
    ("http", "vllm", 8000): frozenset({"172.30.40.3"}),
    ("http", "localhost", 8001): frozenset({"127.0.0.1", "::1"}),
    ("http", "127.0.0.1", 8001): frozenset({"127.0.0.1"}),
    ("http", "::1", 8001): frozenset({"::1"}),
}
VLLM_PATHS = frozenset({"/v1/models", "/v1/chat/completions", "/health", "/version", "/metrics"})
MAGNITUDE_ENDPOINTS = {
    ("http", "magnitude", 10100): frozenset({"172.30.50.3"}),
    ("http", "localhost", 10100): frozenset({"127.0.0.1", "::1"}),
    ("http", "127.0.0.1", 10100): frozenset({"127.0.0.1"}),
    ("http", "::1", 10100): frozenset({"::1"}),
}
MAGNITUDE_PATHS = frozenset({"/inference/v1/models", "/inference/v1/chat/completions", "/health"})
inference_dispatch: ContextVar[str | None] = ContextVar("inference_dispatch", default=None)


def approved_target(url: httpx.URL, settings: "Settings | None" = None) -> frozenset[str]:
    addresses = ENDPOINTS.get((url.scheme, url.host, url.port or 80))
    paths = PATHS
    if settings and settings.local_inference_provider == "magnitude":
        configured = httpx.URL(str(settings.inference_base_url))
        addresses = MAGNITUDE_ENDPOINTS.get((url.scheme, url.host, url.port or 80))
        if (url.scheme, url.host, url.port) != (
            configured.scheme,
            configured.host,
            configured.port,
        ):
            addresses = None
        paths = MAGNITUDE_PATHS
    if settings and settings.local_inference_provider == "vllm":
        configured = httpx.URL(str(settings.inference_base_url))
        addresses = VLLM_ENDPOINTS.get((url.scheme, url.host, url.port or 80))
        if (url.scheme, url.host, url.port) != (
            configured.scheme,
            configured.host,
            configured.port,
        ):
            addresses = None
        paths = VLLM_PATHS
    if settings and settings.deployment_mode == "university":
        configured = httpx.URL(str(settings.ollama_base_url))
        pins = frozenset(settings.university_ollama_ips)
        private_ranges = [
            ipaddress.ip_network(s)
            for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")
        ]
        try:
            valid_pins = pins and all(
                any(ipaddress.ip_address(ip) in network for network in private_ranges)
                for ip in pins
            )
        except ValueError:
            valid_pins = False
        if (
            valid_pins
            and configured.scheme == url.scheme == "https"
            and configured.host == url.host
            and configured.port == url.port
            and url.host in settings.university_ollama_hosts
        ):
            addresses = pins
    if not addresses or url.userinfo or url.query or url.fragment or url.path not in paths:
        raise LLMError(403, "NETWORK_TARGET_DENIED")
    return addresses


class PinnedInferenceTransport(httpx.AsyncBaseTransport):
    def __init__(self, settings: "Settings | None" = None, *, verify=True):
        if verify is False or (
            isinstance(verify, ssl.SSLContext)
            and (not verify.check_hostname or verify.verify_mode != ssl.CERT_REQUIRED)
        ):
            raise ValueError("TLS_VERIFICATION_REQUIRED")
        self.settings = settings
        self.transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False, verify=verify)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        allowed = approved_target(request.url, self.settings)
        loop = asyncio.get_running_loop()
        try:
            records = await loop.getaddrinfo(
                request.url.host, request.url.port, type=socket.SOCK_STREAM
            )
            addresses = {str(ipaddress.ip_address(r[4][0])) for r in records}
        except (OSError, ValueError):
            raise LLMError(503, "INFERENCE_DNS_UNAVAILABLE") from None
        if not addresses or not addresses <= allowed:
            raise LLMError(403, "INFERENCE_DNS_DENIED")
        # Connect to the validated IP, preventing a second DNS lookup/rebinding.
        if request.url.scheme == "https":
            request.extensions["sni_hostname"] = request.url.host
        request.url = request.url.copy_with(host=sorted(addresses)[0])
        return await self.transport.handle_async_request(request)

    async def aclose(self):
        await self.transport.aclose()
