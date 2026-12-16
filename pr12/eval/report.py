"""Зведення прогону за видами у markdown."""
import argparse
import json


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    args = ap.parse_args()
    run = json.load(open(args.run, encoding="utf-8"))

    print(f"# Звіт: {run['meta']['label']}")
    print()
    print("## Метадані")
    for k, v in run["meta"].items():
        print(f"- **{k}**: `{v}`")
    print()
    print("## Зведення за видами")
    print("| kind | pass@k | pass^k | n |")
    print("|---|---|---|---|")
    for kind, s in run["summary"].items():
        print(f"| {kind} | {s['pass@k']:.0%} | {s['pass^k']:.0%} | {s['n']} |")
    print()
    print("## Провалені приклади")
    for r in run["rows"]:
        if not r["pass^k"]:
            failed_checks = [c["name"] for c in r["checks"] if not c["ok"]]
            print(f"- `{r['id']}` ({r['kind']}): "
                  f"{r['passes']}/{r['n']} спроб; перевірки: {failed_checks or '—'}")


if __name__ == "__main__":
    main()