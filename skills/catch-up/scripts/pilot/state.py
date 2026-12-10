import json
from pathlib import Path
from typing import Optional


def load_state(path: Path) -> dict:
    path = Path(path).expanduser()
    if not path.exists():
        return {"lastRun": None, "results": {}}
    state = json.loads(path.read_text())
    state.setdefault("lastRun", None)
    state.setdefault("results", {})
    return state


def save_state(path: Path, state: dict) -> None:
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n")


def result_key(repo: str, number: int, head: str) -> str:
    return f"{repo}#{number}@{head}"


def cached_result(state: dict, repo: str, number: int, head: str) -> Optional[str]:
    entry = state["results"].get(result_key(repo, number, head))
    return entry["result"] if entry else None


def record_result(state: dict, repo: str, number: int, head: str, result: str, when: str) -> None:
    if result not in {"clean", "findings", "decision"}:
        raise ValueError(f"unknown result {result}")
    state["results"][result_key(repo, number, head)] = {"result": result, "at": when}
