from __future__ import annotations

import json
import sys

from app.core.config import settings
from app.core.runtime import readiness_snapshot, validate_production_settings


def main() -> int:
    try:
        validate_production_settings()
    except Exception as exc:
        print(f"PREFLIGHT FALHOU: {exc}", file=sys.stderr)
        print(json.dumps(readiness_snapshot(), ensure_ascii=False, indent=2))
        return 1
    print("PREFLIGHT APROVADO")
    print(json.dumps(readiness_snapshot(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
