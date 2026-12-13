"""评测：四种分块策略 × 两套金标（易 / 难）。

易：问题贴近原文措辞（检验基本可用性）
难：口语化改写，几乎不含原文关键词（检验真正区分度）
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from src.guard import check_scope  # noqa: E402
from src.retrieve import Retriever  # noqa: E402

STRATEGIES = ["fixed", "struct", "merged", "semantic"]
TOP_K = 5


def load(name: str) -> list[dict]:
    return json.loads((config.GOLD_DIR / name).read_text(encoding="utf-8"))


def evaluate(strategy: str, gold: list[dict]) -> dict:
    r = Retriever(strategy)
    hit = {1: 0, 3: 0, 5: 0}
    mrr = 0.0
    n = 0
    for item in gold:
        if not item.get("expect"):
            continue
        n += 1
        hits = r.search(item["question"], k=TOP_K)
        time.sleep(0.12)
        rank = None
        for i, h in enumerate(hits, 1):
            if item["expect"] in h["text"]:
                rank = i
                break
        if rank:
            mrr += 1.0 / rank
            for k in hit:
                if rank <= k:
                    hit[k] += 1
    return {k: hit[k] / n for k in hit} | {"mrr": mrr / n, "n": n}


def refusal(strategy: str, gold: list[dict], only_type: str | None = None) -> tuple[int, int]:
    r = Retriever(strategy)
    ok = total = 0
    for item in gold:
        if item.get("expect"):
            continue
        if only_type and item.get("type") != only_type:
            continue
        total += 1
        hits = r.search(item["question"], k=TOP_K)
        time.sleep(0.12)
        passed, _ = check_scope(hits)
        if not passed:
            ok += 1
    return ok, total


def main() -> None:
    easy = load("questions.json")
    hard = load("questions_hard.json")

    print(f"【易】{len(easy)} 条（可答 {sum(1 for i in easy if i.get('expect'))}）")
    print(f"【难】{len(hard)} 条（改写可答 {sum(1 for i in hard if i.get('expect'))}）\n")

    for title, gold in (("易（贴近原文）", easy), ("难（口语改写）", hard)):
        print(f"== {title} ==")
        print(f"{'策略':<10} {'Hit@1':>7} {'Hit@3':>7} {'Hit@5':>7} {'MRR@5':>7}")
        print("-" * 44)
        for s in STRATEGIES:
            m = evaluate(s, gold)
            print(f"{s:<10} {m[1]:>6.1%} {m[3]:>7.1%} {m[5]:>7.1%} {m['mrr']:>7.3f}")
        print()

    print("== 拒答（用 merged）==")
    out_ok, out_all = refusal("merged", hard, "out")
    in_ok, in_all = refusal("merged", hard, "in_domain")
    print(f"域外问题拒答：{out_ok}/{out_all}")
    print(f"域内无答案拒答：{in_ok}/{in_all}（这部分应由回答层说“没找到”，不是护栏职责）")


if __name__ == "__main__":
    main()