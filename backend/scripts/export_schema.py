"""Export the USR Pydantic model as JSON Schema → shared/schemas/usr.schema.json.

The frontend generates its TypeScript types from this file (``npm run types``), so the
Python models stay the single source of truth. Run after any change to app/schemas/usr.py:

    python scripts/export_schema.py          # write
    python scripts/export_schema.py --check  # exit 1 if the committed schema is stale (CI)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.usr import USR, USR_VERSION  # noqa: E402

TARGET = Path(__file__).resolve().parents[2] / "shared" / "schemas" / "usr.schema.json"


def render() -> str:
    schema = USR.model_json_schema(mode="serialization")
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = f"https://free-wave.local/schemas/usr/{USR_VERSION}"
    schema["title"] = "USR"
    return json.dumps(schema, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    text = render()
    if "--check" in sys.argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != text:
            print(f"{TARGET} is out of date: run python scripts/export_schema.py")
            return 1
        print("schema up to date")
        return 0
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(text, encoding="utf-8")
    print(f"wrote {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
