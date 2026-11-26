"""Sources whose files a person downloads by hand in a browser (data/manual/<source_id>/).

TÜİK's data portal serves its tables to browsers but refuses scripts, and its API needs an account; the project does
not work around that. Instead the maintainer downloads a few tables once a year (docs/MANUAL_DATA.md says which) and
puts them in data/manual/<id>/ with a manual.json:

    {"page": "<portal page the files came from>", "downloaded": "YYYY-MM-DD", "files": {"<file>": "<what it is>"}}

fetch() records each file in data/raw/<id>/manifest.json like a download (url = the page, "manual": true), so the
Almanak cites them with checksums. A missing file is not an error for fetch (the rest of `pipeline all` goes on);
process() raises ManualDataMissing, naming the page and the path the file is expected at.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from . import fetch
from .paths import DATA
from .source import Source
from .store import atomic_write_text

MANUAL = DATA / "manual"


class ManualDataMissing(RuntimeError):
    """A file that must be downloaded by hand is not in data/manual/."""


class ManualSource(Source):
    files: dict[str, str] = {}  # expected file name → what it is

    @property
    def manual_dir(self) -> Path:
        return MANUAL / self.id

    def path(self, name: str) -> Path:
        return self.manual_dir / name

    def _meta(self) -> dict | None:
        p = self.manual_dir / "manual.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    def _missing(self) -> list[str]:
        return [n for n in self.files if not self.path(n).exists()]

    def _message(self, missing: list[str]) -> str:
        meta = self._meta() or {}
        page = meta.get("page") or self.info.homepage
        where = ", ".join(f"data/manual/{self.id}/{n}" for n in missing)
        return f"{self.id}: elle indirilmesi gerekiyor: {page} → {where} (docs/MANUAL_DATA.md)"

    def fetch(self, force: bool = False) -> None:
        meta = self._meta()
        missing = self._missing() if meta else list(self.files)
        if missing:
            print(f"    ! {self._message(missing)}")
            return
        manifest = fetch.read_manifest(self.id)
        for name in self.files:
            body = self.path(name).read_bytes()
            manifest[name] = {
                "url": meta["page"],
                "sha256": hashlib.sha256(body).hexdigest(),
                "bytes": len(body),
                "retrieved": meta.get("downloaded") or datetime.now(timezone.utc).date().isoformat(),
                "manual": True,
            }
        fetch.manifest_path(self.id).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(fetch.manifest_path(self.id), json.dumps(manifest, indent=2, sort_keys=True))
        print(f"    {len(self.files)} manual file(s) recorded")

    def require(self) -> None:
        missing = self._missing() if self._meta() else list(self.files)
        if missing:
            raise ManualDataMissing(self._message(missing))

    def process(self) -> dict:
        """Default: check the files are there and cite them. Sources that parse their files override this and call
        self.require() first."""
        self.require()
        meta = self._meta()
        return {"vintage": f"elle indirildi {meta.get('downloaded', '')}".strip(), "_files": sorted(self.files)}
