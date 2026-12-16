"""Configured request headers stay on the origin they were configured for."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest import mock

from vintagelog import collect, http
from vintagelog.http import FetchResult, fetch, same_origin
from vintagelog.sources import Series, Source
from vintagelog.store import Store

T0 = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


class SameOriginTest(unittest.TestCase):
    def test_default_port_and_case(self) -> None:
        self.assertTrue(same_origin("https://API.example.test/a", "https://api.example.test:443/b?x=1"))
        self.assertFalse(same_origin("https://api.example.test/a", "https://other.example.test/a"))
        self.assertFalse(same_origin("https://api.example.test/a", "https://api.example.test:8443/a"))
        self.assertFalse(same_origin("https://api.example.test/a", "http://api.example.test/a"))


class RedirectHeaderTest(unittest.TestCase):
    def _redirect(self, target: str) -> urllib.request.Request:
        req = urllib.request.Request(
            "https://api.example.test/data",
            headers={"User-Agent": "ua", "Accept": "application/json", "X-Api-Key": "k", "Cookie": "c=1"},
        )
        handler = http._HttpsOnlyRedirectHandler()
        out = handler.redirect_request(req, None, 302, "Found", {}, target)
        assert out is not None
        return out

    def test_cross_origin_redirect_keeps_only_safe_headers(self) -> None:
        out = self._redirect("https://elsewhere.example.test/data")
        self.assertEqual({k.lower() for k, _ in out.header_items()}, {"user-agent", "accept"})

    def test_same_origin_redirect_keeps_headers(self) -> None:
        out = self._redirect("https://api.example.test/moved")
        self.assertIn("x-api-key", {k.lower() for k, _ in out.header_items()})


class CredentialedFetchTest(unittest.TestCase):
    def test_cookie_and_proxy_auth_refuse_redirects(self) -> None:
        for header in ("Cookie", "Proxy-Authorization", "authorization"):
            calls: list[str] = []

            def no_redirect(
                req: urllib.request.Request, timeout: float, calls: list[str] = calls
            ) -> Any:
                calls.append(req.full_url)
                raise OSError("stop")

            with mock.patch.object(http, "_no_redirect_open", no_redirect):
                res = fetch(
                    "https://api.example.test/data",
                    headers={header: "secret"},
                    attempts=1,
                    sleep=lambda _s: None,
                )
            self.assertEqual(calls, ["https://api.example.test/data"], header)
            self.assertFalse(res.ok)


class PaginationHeaderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, next_urls: list[str]) -> list[tuple[str, dict[str, str]]]:
        seen: list[tuple[str, dict[str, str]]] = []
        pending = list(next_urls)

        def fetcher(url: str, *, headers: dict[str, str] | None = None, **_kw: Any) -> FetchResult:
            seen.append((url, dict(headers or {})))
            body = json.dumps({"page": len(seen)}).encode()
            return FetchResult(url=url, status=200, body=body, received_at=T0)

        def next_page(_body: bytes, _cur: str) -> tuple[str | None, dict[str, Any] | None]:
            return (pending.pop(0) if pending else None), None

        spec = Source(
            id="paged",
            provider="Example",
            url="https://api.example.test/data?page=1",
            terms_url="https://api.example.test/terms",
            attribution="Example",
            series=(Series("ex.val", "EX", "u", "u"),),
            parse=lambda _b, _t: [],
            headers=(("X-Api-Key", "secret"),),
            max_pages=5,
            next_page=next_page,
        )
        store = Store(Path(self.tmp) / "store")
        subprocess.run(["git", "init", "-q", str(store.root)], check=False)
        collect.collect_source(
            store, spec, run_id="20261216T120000Z-000000-00000000", backfill=False,
            fetcher=fetcher, collector_commit=None,
        )
        return seen

    def test_next_page_on_another_origin_gets_no_configured_headers(self) -> None:
        seen = self._run(["https://api.example.test/data?page=2", "https://cdn.other.example/data?page=3"])
        self.assertEqual([u for u, _ in seen][-1], "https://cdn.other.example/data?page=3")
        self.assertEqual(seen[0][1], {"X-Api-Key": "secret"})
        self.assertEqual(seen[1][1], {"X-Api-Key": "secret"})
        self.assertEqual(seen[2][1], {})


if __name__ == "__main__":
    unittest.main()
