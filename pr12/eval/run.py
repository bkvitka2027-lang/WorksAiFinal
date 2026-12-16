import argparse
import hashlib
import importlib
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import checks as checks_mod
import judge as judge_mod
from targets import drafts as target_drafts
from targets import agent as target_agent

TARGETS = {"drafts": target_drafts, "agent": target_agent}
KINDS = {"normal", "edge", "negative", "adversarial", "heldout"}


def _load_env(path):
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ[k.strip()] = v.strip()


def load_cases(path):
    with open(path, encoding="utf-8") as f:
        cases = json.load(f)
    for c in cases:
        assert c["id"] and c["kind"] in KINDS and "checks" in c, c
    return cases


def case_hash(cases):
    blob = json.dumps(cases, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def run_one(case, target, no_judge):
    res = target.run(case, fresh=True)
    check_results = checks_mod.run_checks(res, case.get("checks", []))
    passed = all(ok for _n, ok, _d in check_results)

    judge_res = None
    if not no_judge and passed:
        try:
            judge_res = judge_mod.evaluate(
                answer=res.get("text", ""),
                inp=case["input"].get("text") or case["input"].get("question"),
                facts=case["input"].get("facts", {}),
            )
        except Exception as e:
            judge_res = {"ok": False, "error": f"judge_exception: {e}"}
        if judge_res and not judge_res.get("ok"):
            passed = False

    return {
        "id": case["id"],
        "kind": case["kind"],
        "about": case.get("about"),
        "passed": passed,
        "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in check_results],
        "judge": judge_res,
        "output": {
            "text": res.get("text", ""),
            "status": res.get("status"),
            "error": res.get("error"),
            "calls": res.get("calls", []),
            "model": res.get("model"),
            "usage": res.get("usage", {}),
            "cost": res.get("cost", 0.0),
            "elapsed": res.get("elapsed", 0.0),
        },
    }


def summarize(attempts):
    by_id = {}
    for attempt in attempts:
        for r in attempt:
            by_id.setdefault(r["id"], []).append(r)
    rows = []
    for cid, rs in by_id.items():
        kind = rs[0]["kind"]
        passes = [r["passed"] for r in rs]
        rows.append({
            "id": cid,
            "kind": kind,
            "n": len(passes),
            "passes": sum(passes),
            "pass@k": any(passes),
            "pass^k": all(passes),
        })
    kinds = sorted({r["kind"] for r in rows})
    summary = {}
    for k in kinds:
        sel = [r for r in rows if r["kind"] == k]
        summary[k] = {
            "n": len(sel),
            "pass@k": sum(1 for r in sel if r["pass@k"]) / len(sel),
            "pass^k": sum(1 for r in sel if r["pass^k"]) / len(sel),
        }
    return rows, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, choices=TARGETS.keys())
    ap.add_argument("--cases", required=True)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--label", required=True)
    ap.add_argument("--kinds", default=None,
                    help="csv-фільтр видів, напр. adversarial,negative")
    ap.add_argument("--ids", default=None, help="csv-фільтр id")
    ap.add_argument("--no-judge", action="store_true")
    args = ap.parse_args()

    _load_env(os.path.join(HERE, "..", ".env"))

    target = TARGETS[args.target]
    cases = load_cases(args.cases)

    if args.kinds:
        allowed = set(args.kinds.split(","))
        cases = [c for c in cases if c["kind"] in allowed]
    if args.ids:
        allowed = set(args.ids.split(","))
        cases = [c for c in cases if c["id"] in allowed]

    if hasattr(target, "register_mock"):
        for c in cases:
            target.register_mock(c)

    attempts = []
    for i in range(args.k):
        print(f"[{args.label}] спроба {i+1}/{args.k}, прикладів={len(cases)}")
        attempt = [run_one(c, target, args.no_judge) for c in cases]
        attempts.append(attempt)

    rows, summary = summarize(attempts)

    meta = {
        "label": args.label,
        "target": args.target,
        "cases_path": args.cases,
        "cases_hash": case_hash(cases),
        "k": args.k,
        "kinds_filter": args.kinds,
        "ids_filter": args.ids,
        "no_judge": args.no_judge,
        "provider": os.environ.get("LLM_PROVIDER", "openai"),
        "model": os.environ.get("LLM_MODEL"),
        "judge_model": None if args.no_judge else os.environ.get("JUDGE_MODEL"),
        "prompt_version": os.environ.get("PROMPT_VERSION"),
        "temperature": os.environ.get("TEMPERATURE"),
        "started_at": datetime.now(timezone.utc).isoformat(),
    }

    os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
    out_path = os.path.join(HERE, "runs", f"{args.label}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "meta": meta,
            "summary": summary,
            "rows": rows,
            "attempts": attempts,
        }, f, ensure_ascii=False, indent=2)
    print(f"-> {out_path}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()