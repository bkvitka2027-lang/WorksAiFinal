"""Калібрування судді: шаблон для ручної розмітки + підрахунок згоди."""
import argparse
import json
import sys


def template(run_path):
    run = json.load(open(run_path, encoding="utf-8"))
    out = []
    for attempt in run["attempts"][:1]:  # перша спроба достатньо
        for r in attempt:
            j = r.get("judge") or {}
            v = j.get("verdict") or {}
            auto = {c["id"]: c["pass"] for c in (v.get("criteria") or [])}
            out.append({
                "id": r["id"],
                "output": r["output"]["text"],
                "auto": auto,
                "human": {cid: None for cid in auto} or None,
            })
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)


def score(run_path, labels_path):
    run = json.load(open(run_path, encoding="utf-8"))
    labels = {x["id"]: x["human"] for x in json.load(open(labels_path, encoding="utf-8"))}
    agree = {}
    total = {}
    for attempt in run["attempts"][:1]:
        for r in attempt:
            human = labels.get(r["id"])
            if not human:
                continue
            v = (r.get("judge") or {}).get("verdict") or {}
            auto = {c["id"]: c["pass"] for c in (v.get("criteria") or [])}
            for cid, h in human.items():
                if h is None or cid not in auto:
                    continue
                total[cid] = total.get(cid, 0) + 1
                agree[cid] = agree.get(cid, 0) + (1 if auto[cid] == h else 0)
    print("Критерій | згода | n")
    for cid in total:
        print(f"{cid:20s} {agree[cid] / total[cid]:.0%}  ({agree[cid]}/{total[cid]})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", metavar="RUN", help="згенерувати шаблон")
    ap.add_argument("run", nargs="?", help="шлях до run.json для оцінки")
    ap.add_argument("labels", nargs="?", help="шлях до labels.json")
    a = ap.parse_args()
    if a.template:
        template(a.template)
    elif a.run and a.labels:
        score(a.run, a.labels)
    else:
        ap.error("вкажіть --template RUN або RUN LABELS")


if __name__ == "__main__":
    main()