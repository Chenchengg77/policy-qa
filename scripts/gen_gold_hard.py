"""生成「难题集」：口语化提问，几乎不含原文关键词，用来真实区分检索策略。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "gold" / "questions_hard.json"

# (口语化问题, 命中块应包含, 对应文档)
HARD = [
    ("出差去北京住酒店，一晚能报多少钱", "600 元/晚", "差旅管理办法.md"),
    ("出去出差吃饭的钱怎么补", "100 元", "差旅管理办法.md"),
    ("报销单据拖太久还能处理吗", "30 日", "报销制度.md"),
    ("花大钱买东西要几个人报价", "2000 元", "采购流程.md"),
    ("文件盖章要走谁批准", "1 个工作日", "用章管理.md"),
    ("电脑密码用多久必须换", "90 天", "信息安全.md"),
    ("想请一周假找谁批", "部门负责人", "请假与年假.md"),
    ("加班到很晚第二天能补休吗", "3 个月", "加班与调休.md"),
    ("面试完多久会给结果", "3 个工作日", "招聘流程.md"),
    ("年底考核想评优秀难吗", "20%", "绩效考核.md"),
    ("培训费用贵了要签协议吗", "5000 元", "培训管理.md"),
    ("过生日公司有什么表示", "200 元", "员工关怀.md"),
    ("中午在食堂吃饭有补贴吗", "25 元", "食堂与班车.md"),
    ("开车上班停车费多少", "200 元", "停车管理.md"),
    ("朋友来公司要办什么手续", "1 个工作日", "访客接待.md"),
    ("寄合同给对方要走什么流程", "15:00", "快递收发.md"),
    ("开会前要提前订房间吗", "1 小时", "会议室预订.md"),
    ("辞职要提前多久说", "30 日", "离职交接.md"),
    ("公司内部的资料能往外发吗", "3 年", "保密制度.md"),
    ("新员工入职要准备什么材料", "离职证明", "招聘流程.md"),
]

OUT_SCOPE = [
    "今天天气怎么样", "帮我写一首关于春天的诗", "明天股市会涨吗",
    "推荐一部电影", "怎么用 Python 读取 CSV", "帮我翻译一段英文",
    "公司附近有什么好吃的", "怎么申请信用卡", "如何提高睡眠质量", "周末去哪里玩",
]

IN_DOMAIN_MISSING = [
    "产假多少天", "公司有企业年金吗", "离职当天能拿到离职证明吗",
    "加班费可以换成调休吗", "可以带自己的电脑来上班吗", "员工内推有奖励吗",
    "考核结果可以申诉吗", "可以申请外接显示器吗", "车位可以装充电桩吗",
    "食堂可以带家属吗",
]


def main() -> None:
    items = [{"question": q, "expect": e, "doc": d, "answerable": True} for q, e, d in HARD]
    items += [{"question": q, "expect": "", "answerable": True, "type": "out"} for q in OUT_SCOPE]
    items += [{"question": q, "expect": "", "answerable": False, "type": "in_domain"} for q in IN_DOMAIN_MISSING]
    OUT.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"难题集：{len(items)} 条（改写可答 {len(HARD)}、域外 {len(OUT_SCOPE)}、域内无答案 {len(IN_DOMAIN_MISSING)}）")


if __name__ == "__main__":
    main()