"""Safely clean expired job folders and stale temporary directories under the app data root."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from backend.app.services.cleanup_service import cleanup_expired_jobs, cleanup_stale_work_dirs, safe_rmtree
from backend.app.services.history_service import HistoryService


def main() -> int:
    purge_all = "--all" in sys.argv
    settings = get_settings()
    data_dir = settings.resolved_data_dir()
    jobs_root = data_dir / "jobs"
    history = HistoryService(data_dir / "database" / "history.sqlite3")

    if purge_all and jobs_root.exists():
        removed = 0
        for child in list(jobs_root.iterdir()):
            if child.is_dir() and safe_rmtree(jobs_root, child):
                history.mark_output_expired(child.name)
                removed += 1
        print(f"Purged {removed} job directories under {jobs_root}")
        return 0

    stale = cleanup_stale_work_dirs(jobs_root)
    expired = cleanup_expired_jobs(jobs_root, settings.output_retention_hours, history)
    print(f"Cleaned {stale} stale work directories and {expired} expired job directories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
