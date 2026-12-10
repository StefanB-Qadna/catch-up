import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

DEFAULT_REPOS = ["Valorpix/contacto", "QA-DNA/onebdo", "QA-DNA/astra-moments"]


@dataclass
class Config:
    repos: list[str] = field(default_factory=lambda: list(DEFAULT_REPOS))
    login: str = "StefanB-Qadna"
    size_limit: int = 1000
    first_run_days: int = 7


def load_config(path: Path) -> Config:
    path = Path(path).expanduser()
    if not path.exists():
        cfg = Config()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(cfg), indent=2) + "\n")
        return cfg
    raw = json.loads(path.read_text())
    known = {k: v for k, v in raw.items() if k in Config.__dataclass_fields__}
    return Config(**known)
