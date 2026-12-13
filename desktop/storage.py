"""Storage layout for the desktop edition; no automatic migration."""
from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class DesktopStorage:
    root: Path
    instance: Path
    uploads: Path
    exports: Path
    backups: Path
    config: Path
    logs: Path

    @property
    def database(self):
        return self.instance / "prototipado_b.db"

    @property
    def database_uri(self):
        return "sqlite:///" + self.database.as_posix()


def desktop_storage(value=None, *, code_root=None):
    raw = os.environ.get("IPPLIAP_DATA_DIR", "") if value is None else value
    if not str(raw).strip():
        return None
    root = Path(raw).expanduser()
    if not root.is_absolute():
        raise ValueError("IPPLIAP_DATA_DIR must be an absolute path")
    root = root.resolve()
    source = Path(code_root or Path(__file__).resolve().parents[1]).resolve()
    if root == source or source in root.parents or root in source.parents:
        raise ValueError("Choose a data directory separate from the source tree")
    if root == Path(root.anchor):
        raise ValueError("Choose a dedicated data directory, not a drive root")
    paths = [root / name for name in ("instance", "uploads", "exports", "backups", "config", "logs")]
    for path in paths:
        if path.resolve().parent != root:
            raise ValueError("Data subdirectory points outside its expected root")
    for path in [root, *paths]:
        path.mkdir(parents=True, exist_ok=True)
    return DesktopStorage(root, *paths)
