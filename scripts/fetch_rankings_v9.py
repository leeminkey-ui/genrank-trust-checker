#!/usr/bin/env python3
"""호환용 래퍼 — 실제 구현은 scripts/fetch_genrank_api.py 에 있다.

    GENRANK_API_KEY=... python3 scripts/fetch_rankings_v9.py            # 새 에디션일 때만 갱신
    GENRANK_API_KEY=... python3 scripts/fetch_rankings_v9.py --refresh  # 같은 에디션이어도 다시 읽음(구 --refresh)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_genrank_api as api  # noqa: E402


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # 예전에는 "캐시만 사용"이 기본이라 --refresh 가 새 에디션 강제 수집이었다.
    # 지금은 같은 에디션이면 /runs 확인만 하고 생략하므로 --refresh 를 --force 로 옮긴다.
    if "--refresh" in argv:
        argv = ["--force" if a == "--refresh" else a for a in argv]
        argv.append("--no-cache")
    return api.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
