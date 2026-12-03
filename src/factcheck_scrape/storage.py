from __future__ import annotations

import json
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

try:
    import fcntl
except ImportError:  # pragma: no cover - non-POSIX fallback (locking becomes a no-op)
    fcntl = None  # type: ignore[assignment]

from .schema import SCHEMA_VERSION
from .utils import PARSER_VERSION, compute_sha256_file, get_git_commit, utc_now_iso


@contextmanager
def _file_lock(handle):
    """Best-effort exclusive advisory lock over an open file handle.

    Serializes concurrent writers across processes that share a run_id (e.g.
    ``run --spider all``). A no-op where ``fcntl`` is unavailable.
    """

    if fcntl is not None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
    try:
        yield
    finally:
        if fcntl is not None:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@dataclass
class RunCounts:
    items_seen: int = 0
    items_stored: int = 0
    items_deduped: int = 0
    items_invalid: int = 0

    def to_dict(self) -> Dict[str, int]:
        return {
            "items_seen": self.items_seen,
            "items_stored": self.items_stored,
            "items_deduped": self.items_deduped,
            "items_invalid": self.items_invalid,
        }


class RunWriter:
    def __init__(self, data_dir: Path, run_id: str) -> None:
        self.data_dir = Path(data_dir)
        self.run_id = run_id
        self.run_dir = self.data_dir / "runs" / run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.items_path = self.run_dir / "items.jsonl"
        self.run_path = self.run_dir / "run.json"
        self.started_at = utc_now_iso()
        self._items_handle = None

    def _get_items_handle(self):
        if self._items_handle is None or self._items_handle.closed:
            self._items_handle = self.items_path.open("a", encoding="utf-8")
        return self._items_handle

    def write_item(self, item: Dict[str, Any]) -> None:
        # Under `run --spider all`, up to 4 spider subprocesses share this run_id and
        # therefore this items.jsonl. Build the whole line once and hold an exclusive
        # lock across the write so large (>PIPE_BUF) records from different processes
        # cannot interleave into corrupt JSONL lines that readers silently drop.
        line = json.dumps(item, ensure_ascii=False) + "\n"
        handle = self._get_items_handle()
        with _file_lock(handle):
            handle.write(line)
            handle.flush()

    def close(self) -> None:
        if self._items_handle and not self._items_handle.closed:
            self._items_handle.close()

    def update_run(
        self,
        spider_name: str,
        agency_id: str,
        agency_name: str,
        counts: RunCounts,
        spider_started_at: str,
        spider_finished_at: str,
    ) -> None:
        # Serialize the read-modify-write across concurrent spider subprocesses that
        # share this run_id/run.json. Without this, two close_spider() calls race and
        # one spider's entry (plus the recomputed totals) get clobbered; a reader could
        # also observe a truncated file. A persistent lock file guards the critical
        # section and the payload is written atomically via temp-file + rename.
        lock_path = self.run_dir / "run.json.lock"
        with lock_path.open("w") as lock_handle, _file_lock(lock_handle):
            payload = self._load_run()
            if not payload:
                payload = {
                    "run_id": self.run_id,
                    "started_at": self.started_at,
                    "finished_at": spider_finished_at,
                    "spiders": {},
                    "totals": {},
                }

            payload.setdefault("spiders", {})
            payload["spiders"][spider_name] = {
                "agency_id": agency_id,
                "agency_name": agency_name,
                "started_at": spider_started_at,
                "finished_at": spider_finished_at,
                **counts.to_dict(),
            }

            # Update run timestamps
            payload["started_at"] = min(
                payload.get("started_at", self.started_at), spider_started_at
            )
            payload["finished_at"] = max(
                payload.get("finished_at", spider_finished_at), spider_finished_at
            )

            # Update totals
            totals = {
                "items_seen": 0,
                "items_stored": 0,
                "items_deduped": 0,
                "items_invalid": 0,
            }
            for spider_data in payload["spiders"].values():
                totals["items_seen"] += spider_data.get("items_seen", 0)
                totals["items_stored"] += spider_data.get("items_stored", 0)
                totals["items_deduped"] += spider_data.get("items_deduped", 0)
                totals["items_invalid"] += spider_data.get("items_invalid", 0)
            payload["totals"] = totals
            payload["schema_version"] = SCHEMA_VERSION
            payload["parser_version"] = PARSER_VERSION
            payload["git_commit"] = get_git_commit()
            if self.items_path.exists():
                payload["items_sha256"] = compute_sha256_file(self.items_path)

            tmp_path = self.run_path.with_name(self.run_path.name + ".tmp")
            tmp_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            tmp_path.replace(self.run_path)

    def _load_run(self) -> Dict[str, Any]:
        if not self.run_path.exists():
            return {}
        try:
            return json.loads(self.run_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
