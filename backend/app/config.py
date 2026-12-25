"""Paths and limits. Environment variables override the defaults."""

import os
from dataclasses import dataclass
from pathlib import Path

GB = 1024**3
PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Config:
    project_root: Path
    data_dir: Path
    frontend_dist: Path
    host: str = "127.0.0.1"  # fixed on purpose: never reachable from the network
    port: int = 8765
    app_limit_bytes: int = int(4.5 * GB)
    min_free_bytes: int = 5 * GB
    backups_to_keep: int = 7

    @property
    def db_path(self) -> Path:
        return self.data_dir / "almanac.db"

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"

    def ensure_dirs(self) -> None:
        for path in (self.data_dir, self.backup_dir, self.log_dir):
            path.mkdir(parents=True, exist_ok=True)
            path.chmod(0o700)


def load_config() -> Config:
    return Config(
        project_root=PROJECT_ROOT,
        data_dir=Path(os.environ.get("ALMANAC_DATA_DIR", PROJECT_ROOT / "data")).expanduser(),
        frontend_dist=PROJECT_ROOT / "frontend" / "dist",
        port=int(os.environ.get("ALMANAC_PORT", "8765")),
    )
