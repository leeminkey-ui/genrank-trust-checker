#!/usr/bin/env python3
"""scripts/fetch_genrank_api.py 단위 검증 — 실제 네트워크 없이 오류·빈 응답·재시도·캐시 처리 확인.

    python3 scripts/test_fetch_api.py
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_genrank_api as api  # noqa: E402

SAMPLE = {"meta": {"api_version": "v2"}, "category": {"name_ko": "카페·베이커리"}, "week_start": "2026-12-27",
          "previous_week": "2026-12-20", "methodology_version": "7.3", "total": 346,
          "rankings": [{"rank": 1, "slug": "컴포즈커피", "name": "컴포즈커피", "score": 196.1, "previous_rank": 1},
                       {"rank": 2, "slug": "투썸", "name": "투썸", "score": 169.8, "previous_rank": 2}]}


def body(d):
    return json.dumps(d, ensure_ascii=False).encode("utf-8")


class FetchApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache = Path(self.tmp.name) / "cache"
        self.patches = [
            mock.patch.object(api, "CACHE", self.cache),
            mock.patch.object(api.time, "sleep", lambda *_: None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_ok_saves_cache_and_reports_slow(self):
        stats = api.new_stats()
        calls = []

        def fake(url, key, etag=None, timeout=20):
            calls.append((url, etag))
            return 200, {"ETag": '"abc"', "X-RateLimit-Remaining": "29"}, body(SAMPLE), 1700

        with mock.patch.object(api, "_raw_get", fake):
            d = api.api_get("/categories/places-cafes/rankings?language=ko&limit=100&offset=0", "k", stats)
        self.assertEqual(d["week_start"], "2026-12-27")
        self.assertEqual(stats["requests"], 1)
        self.assertEqual(stats["slowest_ms"], 1700)
        self.assertEqual(len(stats["slow"]), 1)          # 1.5초 초과 → 느린 요청 기록
        self.assertEqual(stats["rate_limit_remaining"], "29")
        self.assertTrue(any(self.cache.glob("*.json")))  # 응답 캐시 파일

    def test_304_uses_cache(self):
        stats = api.new_stats()
        seq = [dict(status=200, headers={"ETag": '"e1"'}, body=body(SAMPLE), ms=50),
               dict(status=304, headers={"ETag": '"e1"'}, body=b"", ms=20)]

        def fake(url, key, etag=None, timeout=20):
            x = seq.pop(0)
            return x["status"], x["headers"], x["body"], x["ms"]

        with mock.patch.object(api, "_raw_get", fake):
            api.api_get("/categories/places-cafes/rankings?language=ko", "k", stats)
            d2 = api.api_get("/categories/places-cafes/rankings?language=ko", "k", stats)
        self.assertEqual(d2["rankings"][0]["name"], "컴포즈커피")
        self.assertEqual(stats["not_modified_304"], 1)

    def test_429_retry_after_then_ok(self):
        stats = api.new_stats()
        seq = [dict(status=429, headers={"Retry-After": "3"}, body=b'{"code":"RATE_LIMITED"}', ms=40),
               dict(status=200, headers={"ETag": '"e2"'}, body=body(SAMPLE), ms=60)]

        def fake(url, key, etag=None, timeout=20):
            x = seq.pop(0)
            return x["status"], x["headers"], x["body"], x["ms"]

        with mock.patch.object(api, "_raw_get", fake):
            d = api.api_get("/categories/places-cafes/rankings?language=ko", "k", stats)
        self.assertEqual(d["total"], 346)
        self.assertEqual(stats["retries"], 1)
        self.assertEqual(stats["waits_s"], [3.0])        # Retry-After 준수

    def test_401_not_retried(self):
        stats = api.new_stats()

        def fake(url, key, etag=None, timeout=20):
            return 401, {}, b'{"error":"bad key","code":"UNAUTHORIZED"}', 30

        with mock.patch.object(api, "_raw_get", fake):
            with self.assertRaises(api.ApiError) as cm:
                api.api_get("/runs?language=ko", "k", stats)
        self.assertEqual(cm.exception.status, 401)
        self.assertEqual(cm.exception.code, "UNAUTHORIZED")
        self.assertEqual(stats["requests"], 1)           # 재시도 없음

    def test_503_exhausts_retries(self):
        stats = api.new_stats()

        def fake(url, key, etag=None, timeout=20):
            return 503, {"Retry-After": "1"}, b'{"code":"UNAVAILABLE"}', 30

        with mock.patch.object(api, "_raw_get", fake):
            with self.assertRaises(api.ApiError) as cm:
                api.api_get("/runs?language=ko", "k", stats)
        self.assertEqual(cm.exception.status, 503)
        self.assertEqual(stats["requests"], api.MAX_ATTEMPTS)

    def test_network_error_exhausts_retries(self):
        stats = api.new_stats()

        def fake(url, key, etag=None, timeout=20):
            raise TimeoutError("timed out")

        with mock.patch.object(api, "_raw_get", fake):
            with self.assertRaises(api.ApiError):
                api.api_get("/runs?language=ko", "k", stats)
        self.assertEqual(stats["requests"], api.MAX_ATTEMPTS)

    def test_empty_rankings_rejected(self):
        for bad in ({"week_start": "2026-12-27", "total": 0, "rankings": []},
                    {"week_start": "2026-12-27", "total": 3, "rankings": []},
                    {"total": 3, "rankings": SAMPLE["rankings"]},
                    {"week_start": "2026-12-27", "total": 1, "rankings": [{"rank": 1}]}):
            with self.assertRaises(api.EmptyResultError):
                api.validate_rankings(bad, "places-cafes")
        api.validate_rankings(SAMPLE, "places-cafes")    # 정상 응답은 통과

    def test_main_empty_response_keeps_existing_snapshot(self):
        out = Path(self.tmp.name) / "rankings.json"
        status = Path(self.tmp.name) / "status.json"
        old = {"edition": {"week_start": "2026-12-27"}, "categories": {"places-cafes": {"rankings": [1]}}}
        out.write_text(json.dumps(old), encoding="utf-8")
        empty_500 = {"week_start": "2027-01-03", "total": 0, "rankings": []}

        def fake_raw(url, key, etag=None, timeout=20):
            if url.endswith("/runs?language=ko&weeks=4"):
                runs = {"runs": [{"scope": "national", "language": "ko", "status": "completed", "week_start": "2027-01-03"}]}
                return 200, {}, body(runs), 40
            return 200, {}, body(empty_500), 40

        env = {"GENRANK_API_KEY": "test-key-not-real"}
        with mock.patch.object(api, "_raw_get", fake_raw), mock.patch.object(api, "OUT", out), \
                mock.patch.object(api, "STATUS", status), mock.patch.dict(api.os.environ, env, clear=False):
            rc = api.main([])
        self.assertEqual(rc, 2)                            # 빈 응답 코드
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), old)   # 기존 스냅샷 유지
        st = json.loads(status.read_text(encoding="utf-8"))
        self.assertEqual(st["status"], "empty")
        self.assertIn("비어 있음", st["last_error"])
        self.assertNotIn("test-key-not-real", status.read_text(encoding="utf-8"))

    def test_latest_completed_edition(self):
        runs = {"runs": [
            {"scope": "national", "language": "ko", "status": "failed", "week_start": "2027-01-03"},
            {"scope": "national", "language": "ko", "status": "completed", "week_start": "2026-12-27"},
            {"scope": "regional", "language": "ko", "status": "completed", "week_start": "2027-01-03"},
            {"scope": "national", "language": "ko", "status": "running", "week_start": "2027-01-03"},
        ]}
        self.assertEqual(api.latest_completed_edition(runs), ("2026-12-27", True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
