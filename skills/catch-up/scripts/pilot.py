#!/usr/bin/env python3
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pilot.act import approve_and_merge, post_review, relabel
from pilot.bundle import bundle
from pilot.config import load_config
from pilot.facts import gather
from pilot.gh import GhError, require_login, run_gh
from pilot.state import load_state, record_result, save_state

HOME = Path("~/Documents/catch-up").expanduser()
CONFIG = HOME / "config.json"
STATE = HOME / "state.json"


def parse(argv):
    p = argparse.ArgumentParser(prog="pilot.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gather")
    g.add_argument("--repo")
    g.add_argument("--out", required=True)
    r = sub.add_parser("relabel")
    r.add_argument("repo")
    r.add_argument("number", type=int)
    v = sub.add_parser("review")
    v.add_argument("repo")
    v.add_argument("number", type=int)
    v.add_argument("--head", required=True)
    v.add_argument("--event", required=True)
    v.add_argument("--file", required=True)
    m = sub.add_parser("merge")
    m.add_argument("repo")
    m.add_argument("number", type=int)
    m.add_argument("--head", required=True)
    m.add_argument("--ci-bugs", type=int, required=True)
    m.add_argument("--follow-up", action="store_true")
    m.add_argument("--admin", action="store_true")
    m.add_argument("--ci-comment-id", type=int)
    m.add_argument("--decision-approved", action="store_true")
    b = sub.add_parser("bundle")
    b.add_argument("repo")
    b.add_argument("number", type=int)
    b.add_argument("--head", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--since")
    c = sub.add_parser("record")
    c.add_argument("repo")
    c.add_argument("number", type=int)
    c.add_argument("--head", required=True)
    c.add_argument("--result", required=True, choices=["clean", "findings", "decision"])
    sub.add_parser("finish")
    return p.parse_args(argv)


def run(args) -> dict:
    cfg = load_config(CONFIG)
    state = load_state(STATE)
    today = date.today().isoformat()
    if args.cmd == "gather":
        require_login(run_gh, cfg.login)
        data = gather(run_gh, cfg, state, args.repo, today)
        out = Path(args.out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=2) + "\n")
        return {"out": str(out), "prs": sum(len(r["prs"]) for r in data["repos"]), "errors": [r["error"] for r in data["repos"] if "error" in r]}
    if args.cmd == "relabel":
        relabel(run_gh, args.repo, args.number, cfg.login)
        return {"relabeled": True}
    if args.cmd == "review":
        review = json.loads(Path(args.file).expanduser().read_text())
        url = post_review(run_gh, args.repo, args.number, args.head, args.event, review["body"], review.get("comments", []), cfg.login)
        return {"url": url}
    if args.cmd == "merge":
        return approve_and_merge(run_gh, args.repo, args.number, args.head, args.ci_bugs, args.follow_up, args.admin,
                                 cfg.login, args.ci_comment_id, args.decision_approved, cfg.size_limit)
    if args.cmd == "bundle":
        require_login(run_gh, cfg.login)
        return bundle(run_gh, args.repo, args.number, args.head, Path(args.out), args.since)
    if args.cmd == "record":
        record_result(state, args.repo, args.number, args.head, args.result, today)
        save_state(STATE, state)
        return {"recorded": args.result}
    state["lastRun"] = today
    save_state(STATE, state)
    return {"lastRun": today}


def main(argv=None) -> int:
    args = parse(argv if argv is not None else sys.argv[1:])
    try:
        print(json.dumps(run(args)))
        return 0
    except GhError as e:
        print(json.dumps({"error": str(e)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
