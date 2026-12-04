"""Local TLS contract tests; no requests leave this process's test server.

Run with: python -m unittest discover -s tests -v
The self-signed certificate below is a test fixture, trusted only by the
explicit test connector. Tests require only the standard library and aiohttp.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
import socket
import ssl
import tempfile
import sys
import types
import unittest
from unittest.mock import patch

import aiohttp
from aiohttp import web

try:
    import pytest
except ModuleNotFoundError:
    pass
else:
    # HA's test plugin otherwise blocks even this explicitly local TLS server.
    pytestmark = pytest.mark.usefixtures("socket_enabled")

SOURCE = Path(__file__).resolve().parents[1] / "custom_components" / "brewtools_cloud"
if "_brewtools_unit" not in sys.modules:
    package = types.ModuleType("_brewtools_unit")
    package.__path__ = [str(SOURCE)]
    sys.modules["_brewtools_unit"] = package

from _brewtools_unit.session import (
    BrewtoolsSession,
    EmailUnverified,
    InactiveAccount,
    InvalidCredentials,
    InvalidPageURL,
    LoginRequired,
    PermissionDenied,
    ProtocolError,
    RateLimited,
    RedirectRejected,
    RequestTimedOut,
    SessionExpired,
)

CERTIFICATE = '-----BEGIN CERTIFICATE-----\nMIIC4DCCAcigAwIBAgIBATANBgkqhkiG9w0BAQsFADAaMRgwFgYDVQQDDA9icmV3\ndG9vbHMuY2xvdWQwIBcNMjAwMTAxMDAwMDAwWhgPMjEyMDAxMDEwMDAwMDBaMBox\nGDAWBgNVBAMMD2JyZXd0b29scy5jbG91ZDCCASIwDQYJKoZIhvcNAQEBBQADggEP\nADCCAQoCggEBAKmT8iYzxmusPgUj2QbfXshvH5dNJOTD4Iqx1dITXouLcNTMiFlb\nHXO8VDlKSlhzA793fcKw3xzTs/2mUCNXtzpF7+DVhynpw6UXU5/6SzqYnPfvoQ2T\niPfn/DvcaRnY9biOqmyqjczci50ammhythprB9UlKBlAo2ntr670CqFc28cw/d3+\nSdw7mKpcLN8RMq2Zke97YQBaR/P/Wb9Tq21k/2rTM7kFCqUNiFHD8HYCXs92D3S+\n0dDHbE0/yYfJnN48lxqXSO/qFk7oIbE5F1JovWP6mKRSGE5pvUS1yIxY2Piewg80\noCMaC+a3pd7vg7DNr+0XMQ8NIlJaurQu1ZECAwEAAaMvMC0wGgYDVR0RBBMwEYIP\nYnJld3Rvb2xzLmNsb3VkMA8GA1UdEwEB/wQFMAMBAf8wDQYJKoZIhvcNAQELBQAD\nggEBAB994Z8VgikuJmJlrxRVQEElpTlP+TPmfTeWKVa16YsCtnkpfWQ29gzOVtfD\nErNz7i6M8T5jZKM9DImImo/KP0Td4D0anU17YkyjlYUMowHrse1qnJUHBhP8p8fZ\nh3Q9qflDqnQMD/w24XJNxqTnutMuoNirQGA6hwxomHo39u8WOML7fGod8dhPERkj\nBNfzdn2xFbwaScUD3swYq+DjJodVymwNtfI+raXovJCkwY9Z/O71iK5YFGlVhtxs\nH+8/oVZDLXXrKXTVKfNhTzbeh8gWr2vP62YrkpbARtCtoUg6CCkplldOg8/Artgu\no56wLGai35IOy2d0coHHI3/R/+I=\n-----END CERTIFICATE-----\n'
PRIVATE_KEY = '-----BEGIN RSA PRIVATE KEY-----\nMIIEogIBAAKCAQEAqZPyJjPGa6w+BSPZBt9eyG8fl00k5MPgirHV0hNei4tw1MyI\nWVsdc7xUOUpKWHMDv3d9wrDfHNOz/aZQI1e3OkXv4NWHKenDpRdTn/pLOpic9++h\nDZOI9+f8O9xpGdj1uI6qbKqNzNyLnRqaaHK2GmsH1SUoGUCjae2vrvQKoVzbxzD9\n3f5J3DuYqlws3xEyrZmR73thAFpH8/9Zv1OrbWT/atMzuQUKpQ2IUcPwdgJez3YP\ndL7R0MdsTT/Jh8mc3jyXGpdI7+oWTughsTkXUmi9Y/qYpFIYTmm9RLXIjFjY+J7C\nDzSgIxoL5rel3u+DsM2v7RcxDw0iUlq6tC7VkQIDAQABAoIBAACUVRjUZydluZ14\nWm249T/Mb/W1ymUiUtD+DzQ9Uazzo15LcI9wmhSeeejO0KmFyk5kE/qNpHeFQ0X4\n1mG73eV6JXLj9McKENDj1IAqj7s3NHlSdVuZjzeZE/OEPoTbdzAHdVH6X0QUzqtf\nUsXvrIQlEI+wggVU2JWm+hQElV5v9/QBT/LEJGlBljwiXYpmNNKq3cvUQy1VZG/T\nttvbeII8DzxamP3gIGe0W4Y00VWh9gOwnI6FH81A27a5LIsBhYjKYRPDkAYn03GY\ntg2FI2UaCEKSs/Y/xfVYZZQeFjSqFYfttEus19kASodeu5xAHuw5PPqJLUCRGJdQ\nNIXfXYECgYEA6Of2ulus5iNJiyun1892BPp6oQHQn4+fwBC0z9/tJFhugymH/DQc\npqirkHYOE/ehbk96+lFEjV4MtHBqWPANK7DWDxAsH4eVgoByge7KvBLOv5BbPECL\nuhWw7Dw5Ax8VoIt1MAP+iP8vHVVvhdnheYxS0q5X7fOe5JH2090o5FECgYEAumR5\nNZ8UnMrv/66zLgAYzglYDEjp/YYdwq/pfJCB4TVe/v9qi8An8l2rFCCcXL+2RiXP\nEqNjzCNY5msyVr5/6r9GUsgACZvRwbP07/Lc1kg+M09my6NBhK9upHaaOG3uepNJ\nStugEL6uGd93n10u3iHRqPacUaSRMtoLNEh4zUECgYBZwUrr9nhjGCY3Y9OC74hj\n0sN/WNu1IfxGYCnOElWpNAsisNae8tY3w7iaK2SxfTTQ9gBGhxsL/7qVrtzM+XWZ\n6MQVef4HCJEtgaKfQA8Q+46BdHg0eAtg4wsTfwHZmhkTjarTnjZxRSY6/7nCs3yZ\nAuLIHjf0k3YgT7/3Vbt0gQKBgHns+3TeCOe/wFqqdr8ihRdR+WyfzaBvuMv/smYv\nSSZ+eROpFJMyMW9TYnOaGW56YctlNB1nEAMbJC4l9RnVJ2vxjxjbh1rBuOZSx2im\nn1r0iuuZhw6yTktzTpb6lktPbe50pj73h68sbEq0aVWv6NaZnMI//2VQl0KCa03a\nEluBAoGAd5Yt+QGy12Xh7FRuXMEs+DwJ1w5V1bxTzjBTx3atZllHLQhw+zacomrw\nFgMqqGvtQyT+xSK+jve4MBkkGeyHB9yPN5HSkUgDh+RGB0Bzno+z5EisGvuQh63p\nuE5doIpav5xxpQVZG1M+2MpeBHUvxngxfRmVizEaWfW7OLIINSc=\n-----END RSA PRIVATE KEY-----\n'
EMAIL = "local-test@example.invalid"
PASSWORD = "test-password-must-not-appear-in-errors"


class LocalResolver(aiohttp.abc.AbstractResolver):
    """Keep the real origin while mapping its connection to our local server."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.hosts: list[str] = []

    async def resolve(self, host, port=0, family=socket.AF_INET):
        self.hosts.append(host)
        if host != "brewtools.cloud":
            raise OSError("External network access is forbidden in this test.")
        return [{
            "hostname": host,
            "host": "127.0.0.1",
            "port": self.port,
            "family": socket.AF_INET,
            "proto": 0,
            "flags": socket.AI_NUMERICHOST,
        }]

    async def close(self):
        pass


class SessionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        cert_path = Path(self.temp.name) / "test-cert.pem"
        key_path = Path(self.temp.name) / "test-key.pem"
        cert_path.write_text(CERTIFICATE)
        key_path.write_text(PRIVATE_KEY)
        server_ssl = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_ssl.load_cert_chain(cert_path, key_path)
        self.client_ssl = ssl.create_default_context(cadata=CERTIFICATE)
        self.clients: list[BrewtoolsSession] = []
        self.resolvers: list[LocalResolver] = []
        self.requests: list[tuple[str, str]] = []
        self.login_posts: list[dict] = []
        self.page_cookies: list[str | None] = []
        self.verified_posts: list[dict] = []
        self.write_mode = "normal"
        self.valid_sessions: set[str] = set()
        self.csrf_count = 0
        self.mode = "normal"
        self.page_mode = "normal"
        app = web.Application()
        app.router.add_route("*", "/{path:.*}", self.handle)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        self.site = web.TCPSite(self.runner, "127.0.0.1", 0, ssl_context=server_ssl)
        await self.site.start()
        self.port = self.site._server.sockets[0].getsockname()[1]

    async def asyncTearDown(self):
        for client in self.clients:
            await client.close()
        await self.runner.cleanup()
        self.temp.cleanup()

    def client(self, timeout=1.0):
        resolver = LocalResolver(self.port)
        self.resolvers.append(resolver)
        connector = aiohttp.TCPConnector(ssl=self.client_ssl, resolver=resolver)
        client = BrewtoolsSession(request_timeout=timeout, connector=connector)
        self.clients.append(client)
        return client

    async def handle(self, request):
        self.requests.append((request.method, request.path))
        if request.path == "/login" and request.method == "GET":
            self.csrf_count += 1
            csrf = f"csrf-{self.csrf_count}"
            html = f'<html><head><meta content="{csrf}" name="csrf-token"></head></html>'
            if self.mode == "no_csrf":
                html = "<html>No token</html>"
            response = web.Response(text=html, content_type="text/html")
            response.set_cookie("session", f"pre-{self.csrf_count}", secure=True, httponly=True)
            return response
        if request.path == "/login" and request.method == "POST":
            payload = await request.json()
            observed = {
                "payload": payload,
                "content_type": request.content_type,
                "accept": request.headers.get("Accept"),
                "requested_with": request.headers.get("X-Requested-With"),
                "csrf": request.headers.get("X-CSRF-TOKEN"),
                "cookie": request.cookies.get("session"),
            }
            self.login_posts.append(observed)
            if observed["csrf"] != f"csrf-{self.csrf_count}" or observed["cookie"] != f"pre-{self.csrf_count}":
                return web.json_response({"message": "Token mismatch"}, status=419)
            if self.mode == "csrf_always" or (self.mode == "csrf_once" and len(self.login_posts) == 1):
                return web.json_response({"message": "Token mismatch"}, status=419)
            if self.mode == "invalid":
                return web.json_response({"message": "Wrong email or password."}, status=401)
            if self.mode == "non_json_401":
                return web.Response(text=PASSWORD, status=401)
            if self.mode == "unverified":
                return web.json_response({"email_unverified": True, "message": "Verify email"}, status=403)
            if self.mode == "inactive":
                return web.json_response({"message": "User is inactive."}, status=403)
            if self.mode == "rate":
                return web.json_response({"message": PASSWORD}, status=429, headers={"Retry-After": "17"})
            if self.mode == "slow":
                await asyncio.sleep(0.1)
            if self.mode == "redirect":
                return web.Response(status=302, headers={"Location": "https://elsewhere.invalid/collect"})
            if self.mode == "unexpected":
                return web.json_response({"message": PASSWORD}, status=422)
            if self.mode == "unknown_role":
                return web.json_response([{"name": "Unobserved Role"}])
            session = f"authenticated-{self.csrf_count}"
            self.valid_sessions.add(session)
            response = web.json_response([{"id": 1, "name": "Customer"}])
            response.set_cookie("session", session, secure=True, httponly=True)
            return response

        self.page_cookies.append(request.cookies.get("session"))
        if request.cookies.get("session") not in self.valid_sessions:
            return web.Response(status=302, headers={"Location": "/login"})
        if request.method == "POST":
            self.verified_posts.append({
                "path": request.path,
                "body": await request.read(),
                "csrf": request.headers.get("X-CSRF-TOKEN"),
                "livewire_present": "X-Livewire" in request.headers,
                "livewire": request.headers.get("X-Livewire"),
                "content_type": request.content_type,
            })
            if self.write_mode == "expired":
                return web.Response(status=419)
            if self.write_mode == "redirect":
                return web.Response(status=302, headers={"Location": "https://elsewhere.invalid/collect"})
            return web.json_response({"components": []})
        if self.page_mode == "expired":
            return web.Response(status=302, headers={"Location": "/login"})
        if self.page_mode == "unauthorized":
            return web.Response(status=401)
        if self.page_mode == "redirect":
            return web.Response(status=302, headers={"Location": "/other-page"})
        if self.page_mode == "external_redirect":
            return web.Response(status=302, headers={"Location": "https://elsewhere.invalid/collect"})
        if self.page_mode == "forbidden":
            return web.Response(status=403)
        if self.page_mode == "json":
            return web.json_response({"not": "HTML"})
        if self.page_mode == "oversized":
            return web.Response(text="x" * 1024, content_type="text/html")
        return web.Response(text="<html><h1>Test device</h1></html>", content_type="text/html")

    async def test_login_exact_json_csrf_cookies_and_read(self):
        client = self.client()
        self.assertEqual(await client.login(EMAIL, PASSWORD), ("Customer",))
        self.assertEqual(self.login_posts, [{
            "payload": {"email": EMAIL, "password": PASSWORD, "remember": "on"},
            "content_type": "application/json",
            "accept": "application/json",
            "requested_with": "XMLHttpRequest",
            "csrf": "csrf-1",
            "cookie": "pre-1",
        }])
        self.assertTrue(client.authenticated)
        page = await client.get_authenticated_page("https://brewtools.cloud/devices/known-link")
        self.assertIn("Test device", page)
        self.assertEqual(self.page_cookies, ["authenticated-1"])
        self.assertNotIn(PASSWORD, repr(client.__dict__))

    async def test_get_requires_login_without_network_request(self):
        with self.assertRaises(LoginRequired):
            await self.client().get_authenticated_page("https://brewtools.cloud/devices")
        self.assertEqual(self.requests, [])

    async def test_csrf_refresh_is_bounded_and_updates_cookie(self):
        self.mode = "csrf_once"
        await self.client().login(EMAIL, PASSWORD)
        self.assertEqual(self.csrf_count, 2)
        self.assertEqual(len(self.login_posts), 2)
        self.assertEqual(self.login_posts[1]["csrf"], "csrf-2")
        self.assertEqual(self.login_posts[1]["cookie"], "pre-2")

    async def test_repeated_csrf_rejection_stops(self):
        self.mode = "csrf_always"
        client = self.client()
        with self.assertRaises(ProtocolError):
            await client.login(EMAIL, PASSWORD)
        self.assertEqual(self.csrf_count, 2)
        self.assertEqual(len(self.login_posts), 2)
        self.assertFalse(client.authenticated)

    async def test_known_account_errors(self):
        for mode, error in (
            ("invalid", InvalidCredentials),
            ("non_json_401", InvalidCredentials),
            ("unverified", EmailUnverified),
            ("inactive", InactiveAccount),
        ):
            with self.subTest(mode=mode):
                self.mode = mode
                client = self.client()
                with self.assertRaises(error) as caught:
                    await client.login(EMAIL, PASSWORD)
                self.assertNotIn(PASSWORD, str(caught.exception))
                self.assertNotIn(EMAIL, str(caught.exception))
                self.assertFalse(client.authenticated)

    async def test_rate_limit_has_retry_after_but_no_retry(self):
        self.mode = "rate"
        with self.assertRaises(RateLimited) as caught:
            await self.client().login(EMAIL, PASSWORD)
        self.assertEqual(caught.exception.retry_after, 17)
        self.assertEqual(len(self.login_posts), 1)
        self.assertNotIn(PASSWORD, str(caught.exception))

    async def test_timeout_does_not_retry_login(self):
        self.mode = "slow"
        with self.assertRaises(RequestTimedOut):
            await self.client(timeout=0.03).login(EMAIL, PASSWORD)
        self.assertEqual(len(self.login_posts), 1)

    async def test_login_redirect_never_follows_external_destination(self):
        self.mode = "redirect"
        client = self.client()
        with self.assertRaises(RedirectRejected):
            await client.login(EMAIL, PASSWORD)
        self.assertEqual(self.requests, [("GET", "/login"), ("POST", "/login")])
        self.assertEqual(self.resolvers[0].hosts, ["brewtools.cloud"])
        self.assertFalse(client.authenticated)

    async def test_page_redirects_are_not_followed(self):
        client = self.client()
        await client.login(EMAIL, PASSWORD)
        for mode in ("redirect", "external_redirect"):
            with self.subTest(mode=mode):
                self.page_mode = mode
                before = len(self.requests)
                with self.assertRaises(RedirectRejected):
                    await client.get_authenticated_page("https://brewtools.cloud/devices")
                self.assertEqual(len(self.requests), before + 1)
                self.assertTrue(client.authenticated)
        self.assertEqual(self.resolvers[0].hosts, ["brewtools.cloud"])

    async def test_session_expiry_clears_state_without_reauth(self):
        for mode in ("expired", "unauthorized"):
            with self.subTest(mode=mode):
                self.page_mode = mode
                client = self.client()
                await client.login(EMAIL, PASSWORD)
                with self.assertRaises(SessionExpired):
                    await client.get_authenticated_page("https://brewtools.cloud/devices")
                self.assertFalse(client.authenticated)
                self.assertEqual(client.roles, ())
                before = len(self.requests)
                with self.assertRaises(LoginRequired):
                    await client.get_authenticated_page("https://brewtools.cloud/devices")
                self.assertEqual(len(self.requests), before)

    async def test_url_origin_validation_prevents_requests(self):
        client = self.client()
        for url in (
            "http://brewtools.cloud/devices",
            "https://brewtools.cloud.evil.invalid/devices",
            "https://brewtools.cloud:444/devices",
            "https://elsewhere.invalid/devices",
            "https://user:password@brewtools.cloud/devices",
            "https://brewtools.cloud/devices#fragment",
            "//brewtools.cloud/devices",
            "/devices",
        ):
            with self.subTest(url=url), self.assertRaises(InvalidPageURL):
                await client.get_authenticated_page(url)
        self.assertEqual(self.requests, [])

    async def test_cookie_jars_are_isolated_between_clients(self):
        first, second = self.client(), self.client()
        await first.login(EMAIL, PASSWORD)
        with self.assertRaises(LoginRequired):
            await second.get_authenticated_page("https://brewtools.cloud/devices")
        await second.login(EMAIL, PASSWORD)
        await first.get_authenticated_page("https://brewtools.cloud/devices")
        await second.get_authenticated_page("https://brewtools.cloud/devices")
        self.assertEqual(self.page_cookies, ["authenticated-1", "authenticated-2"])
        await first.close()
        await second.get_authenticated_page("https://brewtools.cloud/devices")
        self.assertTrue(second.authenticated)

    async def test_unknown_login_shape_and_role_fail_without_echoing_body(self):
        for mode in ("unexpected", "unknown_role", "no_csrf"):
            with self.subTest(mode=mode):
                self.mode = mode
                client = self.client()
                with self.assertRaises(ProtocolError) as caught:
                    await client.login(EMAIL, PASSWORD)
                self.assertNotIn(PASSWORD, str(caught.exception))
                self.assertFalse(client.authenticated)

    async def test_non_html_and_oversized_pages_rejected(self):
        client = self.client()
        await client.login(EMAIL, PASSWORD)
        self.page_mode = "json"
        with self.assertRaises(ProtocolError):
            await client.get_authenticated_page("https://brewtools.cloud/devices")
        self.page_mode = "oversized"
        with patch("_brewtools_unit.session.MAX_RESPONSE_BYTES", 512), self.assertRaises(ProtocolError):
            await client.get_authenticated_page("https://brewtools.cloud/devices")

    async def test_livewire_json_headers_and_keepalive_empty_body(self):
        import json

        client = self.client()
        await client.login(EMAIL, PASSWORD)
        payload = {"_token": "page-csrf", "components": [{"snapshot": "unaltered"}]}
        response = await client.post_verified(
            "https://brewtools.cloud/livewire/update",
            csrf_token="page-csrf", payload=payload, livewire=True,
        )
        self.assertEqual(response, {"components": []})
        observed = self.verified_posts[0]
        self.assertEqual(json.loads(observed["body"]), payload)
        self.assertEqual(observed["csrf"], "page-csrf")
        self.assertTrue(observed["livewire_present"])
        self.assertEqual(observed["livewire"], "")
        self.assertEqual(observed["content_type"], "application/json")
        await client.post_verified(
            "https://brewtools.cloud/devices/42/live-mode/ping", csrf_token="page-csrf"
        )
        self.assertEqual(self.verified_posts[1]["body"], b"")
        self.assertFalse(self.verified_posts[1]["livewire_present"])

    async def test_verified_post_no_retry_on_expiry_or_redirect(self):
        for mode, error in (("expired", SessionExpired), ("redirect", RedirectRejected)):
            with self.subTest(mode=mode):
                client = self.client()
                await client.login(EMAIL, PASSWORD)
                self.write_mode = mode
                before = len(self.verified_posts)
                with self.assertRaises(error):
                    await client.post_verified(
                        "https://brewtools.cloud/livewire/update",
                        csrf_token="page-csrf", payload={"components": []}, livewire=True,
                    )
                self.assertEqual(len(self.verified_posts), before + 1)

    async def test_unobserved_post_routes_are_blocked(self):
        client = self.client()
        for url in (
            "https://elsewhere.invalid/livewire/update",
            "https://brewtools.cloud/unknown/action",
            "https://brewtools.cloud/livewire/update?other=true",
        ):
            with self.subTest(url=url), self.assertRaises(InvalidPageURL):
                await client.post_verified(url, csrf_token="page-csrf", payload={}, livewire=True)
        self.assertEqual(self.requests, [])

    async def test_permission_error_does_not_discard_valid_session(self):
        client = self.client()
        await client.login(EMAIL, PASSWORD)
        self.page_mode = "forbidden"
        with self.assertRaises(PermissionDenied):
            await client.get_authenticated_page("https://brewtools.cloud/devices")
        self.assertTrue(client.authenticated)

    async def test_context_manager_closes_resources_after_error(self):
        client = self.client()
        with self.assertRaisesRegex(RuntimeError, "test error"):
            async with client:
                await client.login(EMAIL, PASSWORD)
                raise RuntimeError("test error")
        self.assertTrue(client.closed)
        self.assertFalse(client.authenticated)
        self.assertTrue(client._connector.closed)
        await client.close()


if __name__ == "__main__":
    unittest.main()
