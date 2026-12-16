"""Порівняння двох прогонів: регресії, поліпшення, нестабільні."""
import argparse
import json
import sys


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def to_map(run):
    return {r["id"]: r for r in run["rows"]}


def classify(a, b):
    """a, b: {pass@k, pass^k, n, passes}."""
    all_prev = a["pass^k"]
    all_now = b["pass^k"]
    part_prev = 0 < a["passes"] < a["n"]
    part_now = 0 < b["passes"] < b["n"]
    if part_prev or part_now:
        return "unstable"
    if all_prev and not all_now:
        return "regression"
    if not all_prev and all_now:
        return "improvement"
    if a["passes"] == b["passes"]:
        return "same"
    return "shaky"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    args = ap.parse_args()

    A, B = load(args.baseline), load(args.candidate)
    if A["meta"]["k"] != B["meta"]["k"]:
        print("УВАГА: різні k — порівняння некоректне", file=sys.stderr)

    ma, mb = to_map(A), to_map(B)
    ids = sorted(set(ma) | set(mb))
    buckets = {"regression": [], "improvement": [], "unstable": [], "same": [], "shaky": []}
    for cid in ids:
        if cid not in ma or cid not in mb:
            continue
        cls = classify(ma[cid], mb[cid])
        buckets[cls].append(cid)

    print("=== Порівняння ===")
    print(f"baseline:  {args.baseline} ({A['meta']['label']}, k={A['meta']['k']})")
    print(f"candidate: {args.candidate} ({B['meta']['label']}, k={B['meta']['k']})")
    print()
    for name in ("regression", "improvement", "unstable"):
        print(f"{name}: {buckets[name] or '—'}")
    print()
    print("За видами:")
    for kind in sorted(A["summary"]):
        sa = A["summary"][kind]
        sb = B["summary"].get(kind, {})
        print(f"  {kind:12s} pass@k {sa['pass@k']:.0%} -> {sb.get('pass@k', 0):.0%} | "
              f"pass^k {sa['pass^k']:.0%} -> {sb.get('pass^k', 0):.0%} | n={sa['n']}")


if __name__ == "__main__":
    main()