#!/usr/bin/env python3
"""GenRank.com API v2 실제 호출 → data/genrank_v9_rankings.json + data/genrank_api_status.json.

주간 자동 갱신(매주 월·화 07:30 KST, .github/workflows/refresh-genrank.yml 또는
scripts/weekly_refresh.sh)과 로컬 실행이 같은 이 스크립트를 쓴다.

하는 일
  1) GET /runs?language=ko&weeks=4 로 주간 측정 상태를 읽어 **완료(completed)된 최신 에디션**을 찾는다.
     (새 주 측정이 아직 running 이면 아직 갱신하지 않고 status="pending_run" 으로 끝낸다.)
  2) 최신 완료 에디션이 지금 저장된 에디션(data/genrank_v9_rankings.json)보다 새로울 때만
     GET /categories/{key}/rankings?language=ko&limit=&offset=&week= 로 9개 분야 순위를 다시 읽는다.
  3) 응답을 data/ 에 저장하고, 호출 기록·확인 시각·지연·재시도를 data/genrank_api_status.json 에 남긴다.

안정성 처리 (모든 요청 공통)
  - API 키는 환경변수 GENRANK_API_KEY 에서만 읽고 파일·로그·화면 어디에도 쓰지 않는다.
  - 타임아웃 20초. 요청이 1.5초(SLOW_MS) 넘게 걸리면 slow 목록에 기록한다.
  - 429/503/500: Retry-After(또는 지수 백오프)만큼 기다렸다가 최대 4회 재시도.
  - ETag / If-None-Match: 304 면 .cache/genrank_api 의 이전 응답을 그대로 쓴다.
  - 빈 응답(rankings=[] · total=0 · week_start 없음)은 EmptyResultError 로 거부하고
    기존 스냅샷(data/genrank_v9_rankings.json)을 덮어쓰지 않는다.
  - 401(키 거부)·403·404 는 재시도하지 않고 원인 코드만 남긴다.

Usage:
    GENRANK_API_KEY=... python3 scripts/fetch_genrank_api.py            # 새 에디션일 때만 갱신
    GENRANK_API_KEY=... python3 scripts/fetch_genrank_api.py --force    # 같은 에디션이어도 다시 읽음
    GENRANK_API_KEY=... python3 scripts/fetch_genrank_api.py --check    # /runs 만 호출해 새 에디션 확인
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "genrank_api"
OUT = ROOT / "data" / "genrank_v9_rankings.json"
STATUS = ROOT / "data" / "genrank_api_status.json"
BASE = "https://www.genrank.com/api/v2"
KST = timezone(timedelta(hours=9))
UA = "genrank-weekend-planner/1.0 (+https://leeminkey-ui.github.io/genrank-trust-checker/)"
TIMEOUT_S = 20
SLOW_MS = 1500
PACING_S = 2.2          # 분당 30회 제한(해커톤 개발 트랙 키) 안에서 안전하게
MAX_ATTEMPTS = 4
REFRESH_SCHEDULE = "매주 월·화 07:30 KST (GitHub Actions refresh-genrank.yml · scripts/weekly_refresh.sh)"

# 분야 key → [(limit, [offset...])]  — 주말 코스 후보가 나오는 9개 분야
CATS = {
    "places-cafes": [(100, [0])],
    "services-restaurant-brands": [(100, [0])],
    "places-dining": [(40, [0])],
    "places-dining-korean": [(40, [0])],
    "places-dining-western": [(40, [0])],
    "places-dining-japanese": [(40, [0])],
    "places-travel-attractions": [(100, [0, 100, 200])],
    "places-travel-beaches": [(40, [0])],
    "places-accommodations": [(100, [0])],
}


class ApiError(RuntimeError):
    """API 오류(HTTP 상태·코드·원인 메시지)."""

    def __init__(self, message, *, status=None, code=None, retryable=False):
        super().__init__(message)
        self.status = status
        self.code = code
        self.retryable = retryable


class EmptyResultError(ApiError):
    """응답은 200이지만 내용이 비었을 때."""


def now_kst() -> datetime:
    return datetime.now(KST)


def now_kst_iso() -> str:
    return now_kst().isoformat(timespec="seconds")


def _raw_get(url: str, key: str, etag: str | None = None, timeout: int = TIMEOUT_S):
    """GET 1회. HTTP 오류도 예외 대신 (status, headers, body, ms) 로 돌려준다."""
    headers = {"Authorization": "Bearer " + key, "Accept": "application/json", "User-Agent": UA}
    if etag:
        headers["If-None-Match"] = etag
    req = urllib.request.Request(url, headers=headers)
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return r.status, dict(r.headers), body, int((time.monotonic() - t0) * 1000)
    except urllib.error.HTTPError as ex:
        body = b""
        try:
            body = ex.read() or b""
        except Exception:  # noqa: BLE001
            pass
        return ex.code, dict(ex.headers or {}), body, int((time.monotonic() - t0) * 1000)


def _header(headers: dict, name: str):
    for k, v in headers.items():
        if k.lower() == name.lower():
            return v
    return None


def _retry_after_seconds(headers: dict, default: float) -> float:
    raw = _header(headers, "Retry-After")
    if raw:
        try:
            return max(1.0, min(60.0, float(raw)))
        except ValueError:
            pass
    return default


def api_get(path: str, key: str, stats: dict, *, use_cache: bool = True) -> dict:
    """GenRank.com API v2 GET + 재시도 + ETag 캐시 + 빈 응답 검증."""
    url = BASE + path
    CACHE.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".json")
    meta_file = cache_file.with_suffix(".meta.json")
    etag = None
    if use_cache and cache_file.exists() and meta_file.exists():
        try:
            etag = json.loads(meta_file.read_text(encoding="utf-8")).get("etag")
        except Exception:  # noqa: BLE001
            etag = None

    last_err: ApiError | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        stats["requests"] += 1
        try:
            status, headers, body, ms = _raw_get(url, key, etag=etag)
        except Exception as ex:  # URLError·timeout·연결 끊김
            ms = None
            last_err = ApiError(f"네트워크 오류: {type(ex).__name__}: {str(ex)[:160]}", retryable=True)
        else:
            stats["slowest_ms"] = max(stats["slowest_ms"], ms)
            if ms > SLOW_MS:
                stats["slow"].append({"path": path, "ms": ms})
            rl = _header(headers, "X-RateLimit-Remaining")
            if rl is not None:
                stats["rate_limit_remaining"] = rl
            qd = _header(headers, "X-Quota-Remaining")
            if qd is not None:
                stats["quota_day_remaining"] = qd
            qm = _header(headers, "X-Quota-Month-Remaining")
            if qm is not None:
                stats["quota_month_remaining"] = qm

            if status == 304:
                stats["not_modified_304"] += 1
                if cache_file.exists():
                    return json.loads(cache_file.read_text(encoding="utf-8"))
                last_err = ApiError("304 응답이지만 캐시 파일이 없음", status=304, retryable=False)
                break
            if status == 200:
                try:
                    data = json.loads(body.decode("utf-8"))
                except Exception as ex:  # noqa: BLE001
                    last_err = ApiError(f"JSON 파싱 실패: {str(ex)[:120]}", status=200, retryable=True)
                    data = None
                if data is not None:
                    new_etag = _header(headers, "ETag")
                    cache_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    meta_file.write_text(json.dumps({"path": path, "etag": new_etag, "fetched_at": now_kst_iso()},
                                                    ensure_ascii=False), encoding="utf-8")
                    return data
            else:
                code, message = None, ""
                try:
                    err = json.loads(body.decode("utf-8"))
                    code = err.get("code")
                    message = str(err.get("error") or "")[:200]
                except Exception:  # noqa: BLE001
                    message = body[:160].decode("utf-8", "replace")
                retryable = status in (429, 500, 503) or status >= 500
                last_err = ApiError(f"HTTP {status} {code or ''} {message}".strip(), status=status, code=code,
                                    retryable=retryable)
                if not retryable:
                    # 401(키 거부)·403·404·400 은 다시 보내도 같은 답 → 바로 실패
                    raise last_err
                if attempt < MAX_ATTEMPTS:
                    default_wait = 2.0 * (2 ** (attempt - 1))
                    wait = _retry_after_seconds(headers, default_wait)
                    stats["retries"] += 1
                    stats["waits_s"].append(round(wait, 1))
                    time.sleep(wait)
                    continue
        # 네트워크 오류 재시도
        if attempt < MAX_ATTEMPTS:
            wait = 2.0 * (2 ** (attempt - 1))
            stats["retries"] += 1
            stats["waits_s"].append(wait)
            time.sleep(wait)
            continue
    raise last_err or ApiError("알 수 없는 API 오류")


def validate_rankings(data: dict, key: str) -> None:
    """빈 응답·깨진 응답 거부."""
    if not isinstance(data, dict):
        raise EmptyResultError(f"{key}: 응답이 객체가 아님")
    rows = data.get("rankings")
    if not rows:
        raise EmptyResultError(f"{key}: rankings 가 비어 있음 (total={data.get('total')})")
    if not data.get("week_start"):
        raise EmptyResultError(f"{key}: week_start 없음")
    if data.get("total") == 0:
        raise EmptyResultError(f"{key}: total=0")
    for r in rows:
        if not isinstance(r, dict) or not r.get("slug") or not r.get("name") or r.get("rank") is None \
                or r.get("score") is None:
            raise EmptyResultError(f"{key}: 순위 행 형식 오류 {str(r)[:80]}")


def new_stats() -> dict:
    return {"requests": 0, "retries": 0, "slow": [], "slowest_ms": 0, "not_modified_304": 0, "waits_s": [],
            "rate_limit_remaining": None, "quota_day_remaining": None, "quota_month_remaining": None}


def read_existing() -> dict:
    if OUT.exists():
        try:
            return json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"edition": None, "categories": {}}


def read_old_status() -> dict:
    if STATUS.exists():
        try:
            return json.loads(STATUS.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {}


def write_status(status: dict) -> None:
    STATUS.write_text(json.dumps(status, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def latest_completed_edition(runs: dict) -> tuple[str | None, bool]:
    """(완료된 최신 national 에디션 week_start, 그 뒤 running 인 주가 있는지)."""
    rows = runs.get("runs") or []
    done = [r for r in rows if r.get("scope") == "national" and r.get("language") in ("ko", None)
            and r.get("status") == "completed" and r.get("week_start")]
    running = [r for r in rows if r.get("scope") == "national" and r.get("language") in ("ko", None)
               and r.get("status") == "running" and r.get("week_start")]
    if not done:
        return None, bool(running)
    latest = max(r["week_start"] for r in done)
    return latest, any(r["week_start"] > latest for r in running)


def fetch_category(key: str, limit: int, offsets: list[int], api_key: str, stats: dict,
                   week: str | None) -> dict:
    merged: dict[int, dict] = {}
    total = None
    first = None
    for off in offsets:
        params = {"language": "ko", "limit": limit, "offset": off}
        if week:
            params["week"] = week
        path = f"/categories/{urllib.parse.quote(key)}/rankings?" + urllib.parse.urlencode(params)
        d = api_get(path, api_key, stats)
        validate_rankings(d, key)
        stats["endpoints_called"].append(path)
        if first is None:
            first = d
        total = d.get("total", total)
        for r in d.get("rankings", []):
            merged[r["rank"]] = {"rank": r["rank"], "slug": r["slug"], "name": r["name"],
                                 "score": r["score"], "prev": r.get("previous_rank")}
        if off + limit < (d.get("total") or 0) and off + limit < 300 and len(offsets) == 1:
            break  # 설정된 offset 범위만 사용
        time.sleep(PACING_S)
    if not merged:
        raise EmptyResultError(f"{key}: 병합된 순위 0건")
    d0 = first
    return {
        "key": key,
        "name": (d0.get("category") or {}).get("name_ko") if isinstance(d0.get("category"), dict) else d0.get("name_ko"),
        "total": total,
        "week_start": d0.get("week_start"),
        "previous_week": d0.get("previous_week"),
        "methodology_version": d0.get("methodology_version"),
        "api_version": (d0.get("meta") or {}).get("api_version") or "v2",
        "rankings": [merged[i] for i in sorted(merged)],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="GenRank.com API v2 주간 갱신")
    ap.add_argument("--force", action="store_true", help="같은 에디션이어도 API에서 다시 읽음")
    ap.add_argument("--check", action="store_true", help="/runs 만 호출해 새 에디션 여부만 확인")
    ap.add_argument("--no-cache", action="store_true", help="ETag 캐시를 쓰지 않음")
    args = ap.parse_args(argv)

    api_key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not api_key:
        print("GENRANK_API_KEY 환경변수가 없습니다 — 기존 스냅샷을 그대로 둡니다.", file=sys.stderr)
        return 1

    existing = read_existing()
    old_edition = existing.get("edition") or {}
    old_week = old_edition.get("week_start")
    old_status = read_old_status()
    stats = new_stats()
    stats["endpoints_called"] = []
    started_at = now_kst_iso()

    # ① /runs — 주간 측정 상태 확인
    try:
        runs = api_get("/runs?language=ko&weeks=4", api_key, stats)
        stats["endpoints_called"].append("/runs?language=ko&weeks=4")
    except ApiError as ex:
        print(f"API 오류 (/runs): {ex}", file=sys.stderr)
        write_status({**old_status, "status": "error", "checked_at_kst": now_kst_iso(),
                      "last_error": str(ex), "last_error_at_kst": now_kst_iso(),
                      "error_http_status": ex.status, "error_code": ex.code,
                      "previous_success": old_status.get("previous_success") or old_status.get("edition_week")})
        return 1

    latest_week, pending_running = latest_completed_edition(runs)
    if not latest_week:
        print("완료된 national 한국어 측정(/runs)을 찾지 못했습니다.", file=sys.stderr)
        write_status({**old_status, "status": "error", "checked_at_kst": now_kst_iso(),
                      "last_error": "완료된 national 한국어 run 없음"})
        return 1

    print(f"/runs → 완료된 최신 에디션 {latest_week} (저장된 에디션 {old_week or '없음'})"
          + (" · 새 주 측정 running" if pending_running else ""))

    same = old_week is not None and latest_week <= old_week
    if same and not args.force:
        status = {
            "source": "GenRank.com API v2",
            "base_url": BASE,
            "status": "unchanged",
            "edition_week": old_week,
            "latest_completed_edition": latest_week,
            "previous_week": old_edition.get("previous_week"),
            "methodology_version": old_edition.get("methodology_version"),
            "api_version": old_edition.get("api_version") or "v2",
            "checked_at_kst": now_kst_iso(),
            "updated_at_kst": old_edition.get("fetched_at_kst") or old_status.get("updated_at_kst"),
            "requests": stats["requests"], "retries": stats["retries"],
            "slow_requests": stats["slow"], "slowest_ms": stats["slowest_ms"],
            "not_modified_304": stats["not_modified_304"],
            "rate_limit_remaining": stats["rate_limit_remaining"],
            "quota_day_remaining": stats["quota_day_remaining"],
            "quota_month_remaining": stats["quota_month_remaining"],
            "endpoints": stats["endpoints_called"] + ["/categories/{key}/rankings?language=ko (생략 — 같은 에디션)"],
            "refresh_schedule": REFRESH_SCHEDULE,
            "last_error": None, "last_error_at_kst": old_status.get("last_error_at_kst"),
            "previous_success": old_status.get("previous_success") or (old_edition if old_week else None),
        }
        write_status(status)
        print(f"이미 최신 에디션입니다 ({old_week}) — 분야 순위는 다시 읽지 않았습니다. "
              f"(requests={stats['requests']}, 304={stats['not_modified_304']})")
        return 0

    if args.check:
        print(f"새 에디션 있습니다: {latest_week} (저장 {old_week}). --check 라서 쓰지 않았습니다.")
        return 0

    # ② 새 에디션(또는 --force): 9개 분야 순위 다시 읽기
    categories = {}
    edition = None
    try:
        for key, parts in CATS.items():
            merged: dict[int, dict] = {}
            total = None
            first = None
            for limit, offsets in parts:
                for off in offsets:
                    params = {"language": "ko", "limit": limit, "offset": off, "week": latest_week}
                    path = f"/categories/{urllib.parse.quote(key)}/rankings?" + urllib.parse.urlencode(params)
                    d = api_get(path, api_key, stats, use_cache=not args.no_cache)
                    validate_rankings(d, key)
                    stats["endpoints_called"].append(path)
                    if first is None:
                        first = d
                    if d.get("week_start") and d.get("week_start") != latest_week:
                        raise EmptyResultError(f"{key}: 요청 주 {latest_week} 와 응답 주 {d.get('week_start')} 불일치")
                    total = d.get("total", total)
                    for r in d.get("rankings", []):
                        merged[r["rank"]] = {"rank": r["rank"], "slug": r["slug"], "name": r["name"],
                                             "score": r["score"], "prev": r.get("previous_rank")}
                    time.sleep(PACING_S)
            if not merged:
                raise EmptyResultError(f"{key}: 병합된 순위 0건")
            cat_name = None
            if isinstance(first.get("category"), dict):
                cat_name = first["category"].get("name_ko")
            cat_name = cat_name or first.get("name_ko") or key
            categories[key] = {"key": key, "name": cat_name, "total": total,
                               "rankings": [merged[i] for i in sorted(merged)]}
            if edition is None:
                edition = {"week_start": first.get("week_start"), "previous_week": first.get("previous_week"),
                           "methodology_version": first.get("methodology_version"),
                           "api_version": (first.get("meta") or {}).get("api_version") or "v2"}
            print(f"  {key}: {len(merged)}개 (총 {total}) · {first.get('week_start')}")
    except ApiError as ex:
        print(f"API 오류 — 기존 스냅샷 유지: {ex}", file=sys.stderr)
        write_status({**old_status, "status": "empty" if isinstance(ex, EmptyResultError) else "error",
                      "checked_at_kst": now_kst_iso(), "last_error": str(ex), "last_error_at_kst": now_kst_iso(),
                      "error_http_status": ex.status, "error_code": ex.code,
                      "requests": stats["requests"], "retries": stats["retries"],
                      "previous_success": old_status.get("previous_success") or (old_edition if old_week else None)})
        return 2 if isinstance(ex, EmptyResultError) else 1

    fetched_at = now_kst().date().isoformat()
    edition_out = {**(edition or {}), "fetched_at": fetched_at, "fetched_at_kst": now_kst_iso(),
                   "fetched_via": "GenRank.com API v2 (scripts/fetch_genrank_api.py)"}
    try:
        next_edition = (datetime.fromisoformat(edition_out["week_start"]).date() + timedelta(days=7)).isoformat()
    except Exception:  # noqa: BLE001
        next_edition = None
    edition_out["next_edition"] = next_edition
    out = {
        "edition": edition_out,
        "source": "GenRank.com API v2",
        "base_url": BASE,
        "endpoints": [e.split("?")[0] for e in stats["endpoints_called"]],
        "categories": categories,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")

    status = {
        "source": "GenRank.com API v2",
        "base_url": BASE,
        "status": "updated",
        "edition_week": edition_out["week_start"],
        "latest_completed_edition": latest_week,
        "previous_week": edition_out.get("previous_week"),
        "methodology_version": edition_out.get("methodology_version"),
        "api_version": edition_out.get("api_version"),
        "next_edition": next_edition,
        "checked_at_kst": now_kst_iso(),
        "updated_at_kst": now_kst_iso(),
        "requests": stats["requests"], "retries": stats["retries"],
        "slow_requests": stats["slow"], "slowest_ms": stats["slowest_ms"],
        "not_modified_304": stats["not_modified_304"],
        "rate_limit_remaining": stats["rate_limit_remaining"],
        "quota_day_remaining": stats["quota_day_remaining"],
        "quota_month_remaining": stats["quota_month_remaining"],
        "categories": {k: {"rows": len(v["rankings"]), "total": v["total"]} for k, v in categories.items()},
        "endpoints": stats["endpoints_called"],
        "refresh_schedule": REFRESH_SCHEDULE,
        "last_error": None, "last_error_at_kst": None,
        "previous_success": old_status.get("previous_success") or old_status.get("updated_at_kst"),
    }
    write_status(status)
    print(f"✓ {OUT.name} 갱신 — 에디션 {edition_out['week_start']} · 방법론 v{edition_out['methodology_version']} · "
          f"요청 {stats['requests']}회 · 재시도 {stats['retries']} · 최장 {stats['slowest_ms']}ms")
    print("다음: python3 scripts/build_course_data.py && python3 scripts/build_v9.py && python3 scripts/verify_v9.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
