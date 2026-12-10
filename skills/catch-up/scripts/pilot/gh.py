import json
import subprocess
from typing import Any, Callable, Optional

GhRunner = Callable[..., str]


class GhError(Exception):
    pass


def run_gh(args: list[str], input: Optional[str] = None) -> str:
    proc = subprocess.run(["gh", *args], input=input, capture_output=True, text=True)
    if proc.returncode != 0:
        raise GhError(proc.stderr.strip() or f"gh {' '.join(args)} failed")
    return proc.stdout


def gh_json(gh: GhRunner, args: list[str]) -> Any:
    return json.loads(gh(args))


def require_login(gh: GhRunner, expected: str) -> None:
    actual = gh(["api", "user", "--jq", ".login"]).strip()
    if actual != expected:
        raise GhError(f"gh is logged in as {actual}, expected {expected}")
