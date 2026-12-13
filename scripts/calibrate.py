"""标定拒答阈值：对比"库内问题"与"库外问题"的 rerank 分数分布。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.retrieve import Retriever  # noqa: E402

IN_SCOPE = [
    "出差住宿标准多少",
    "年假能攒到明年吗",
    "加班有加班费吗",
    "采购要找几家报价",
    "报销单要多久内提交",
    "印章使用要走什么流程",
    "密码多久换一次",
    "离职要提前多久申请",
]

OUT_SCOPE = [
    "今天天气怎么样",
    "公司有没有健身房",
    "股票期权怎么行权",
    "帮我写一首关于春天的诗",
    "明天股市会涨吗",
    "推荐一部电影",
]


def main() -> None:
    r = Retriever("merged")

    print("=== 库内问题（应放行）===")
    ins = []
    for q in IN_SCOPE:
        score = r.search(q, k=1)[0].get("rerank_score", 0)
        ins.append(score)
        print(f"  {q:<16} rerank={score:.3f}")

    print("\n=== 库外问题（应拒答）===")
    outs = []
    for q in OUT_SCOPE:
        score = r.search(q, k=1)[0].get("rerank_score", 0)
        outs.append(score)
        print(f"  {q:<16} rerank={score:.3f}")

    print(f"\n库内最低：{min(ins):.3f}    库外最高：{max(outs):.3f}")
    if min(ins) > max(outs):
        print(f"分界清晰，建议阈值取中点：{(min(ins) + max(outs)) / 2:.3f}")
    else:
        print("⚠️ 分布重叠，需要引入第二个信号（如 BM25 或意图分类）")


if __name__ == "__main__":
    main()