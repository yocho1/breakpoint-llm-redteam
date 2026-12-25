"""Write the OpenAPI schema to frontend/openapi.json (source for generated TypeScript types)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from breakpoint_api.config import Settings
from breakpoint_api.main import create_app


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parents[2] / "frontend" / "openapi.json"
    app = create_app(Settings(_env_file=None, database_url="sqlite://"))  # type: ignore[call-arg]
    out.write_text(json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
