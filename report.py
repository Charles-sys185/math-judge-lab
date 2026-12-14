"""Render a self-contained Chinese report from two completed evaluation runs."""
import argparse
from html import escape as esc
from pathlib import Path

from compare import compare
from verify import BASE, latest, lexical_check, load_run

REPORT = BASE / "Judge实验手册.html"


STYLE = """
:root{--ink:#182c42;--soft:#53667a;--blue:#3764b1;--teal:#007467;--ochre:#ac4b20;--line:#dce4eb;--paper:#fff;--muted:#eef3f7}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#f4f6f9;font:15px/1.7 "Segoe UI","Microsoft YaHei","PingFang SC",sans-serif;font-variant-numeric:tabular-nums}
header{background:#12293e;color:white}
nav,main{width:min(1040px,92%);margin:auto}
nav,nav div,.heading,.lead{display:flex;align-items:center;justify-content:space-between;gap:14px}
nav{min-height:50px;font-size:14px}
nav b{letter-spacing:1.8px;font-size:14px}
nav b::before{content:"";display:inline-block;height:12px;width:5px;background:#62d9c2;box-shadow:6px 0 #337b90;transform:skew(-16deg);margin-right:16px}
nav div{gap:25px}
a{color:var(--teal);text-underline-offset:4px}
nav a{color:#f5fcff;text-decoration:none}
a:hover{text-decoration:underline}
h1,h2,h3,p{margin:0}
h1{font-size:30px;letter-spacing:.3px;line-height:1.4}
h2{font-size:19px;line-height:1.5}
h3{font-size:16px;margin:17px 0 7px}
p+p{margin-top:9px}
.lead{padding:19px 0 13px}
.lead p{color:var(--soft);margin-top:6px}
.meta{text-align:right;color:var(--soft);font-size:14px;line-height:1.75}
.meta b{display:block;color:var(--ink);font-family:Consolas,monospace;letter-spacing:.3px}
section{border:1px solid var(--line);background:var(--paper);border-radius:10px;padding:18px 24px;margin-bottom:16px;scroll-margin-top:12px}
.heading{margin-bottom:10px}
.heading span,.note,footer{color:var(--soft);font-size:14px}
.heading span{text-align:right}
table{border-spacing:0;border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:right;padding:6px 12px;border-bottom:1px solid #e7ecf0}
th{color:var(--soft);font-weight:500;background:var(--muted)}
th:first-child,td:first-child{text-align:left}
tr:last-child td{border-bottom:none}
.scores tbody td{font-size:15px;padding:8px 12px}
.scores td:first-child{font-weight:600;width:24%}
.scores th:nth-child(2){text-align:left;width:37%}
.score{display:grid;grid-template-columns:1fr 60px 68px;gap:8px;align-items:center}
.bar{height:9px;background:#e6ecf2;border-radius:2px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--blue)}
.score b{color:var(--blue)}
.selected .score b,.positive{color:var(--teal)}
.selected .bar i{background:var(--teal)}
.selected{background:#f0f9f7}
.negative{color:var(--ochre)}
.highlight{margin-top:13px;padding:10px 13px;background:#f4f7fa;color:#32495e;font-size:14px;border-left:3px solid #87a3bd}
.dual{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.dual section{padding:16px 23px}
.dual td,.dual th{padding:4px 9px}
.change{display:grid;grid-template-columns:repeat(4,1fr);text-align:center;gap:0;margin:16px 0}
.change div{font-size:13px;color:var(--soft);border-left:1px solid var(--line)}
.change div:first-child{border:0}
.change b{display:block;font-size:27px;line-height:1.25;margin-bottom:4px}
.lede{font-weight:600;margin-bottom:6px}
code{font-family:Consolas,monospace;overflow-wrap:anywhere}
details{border-top:1px solid var(--line);padding:10px 0}
summary{font-weight:600;cursor:pointer}
summary span{color:var(--soft);margin:0 12px;font-weight:400}
summary code{display:inline-block;min-width:85px;color:var(--soft)}
summary b{display:inline-block;min-width:75px}
details[open]>summary{color:var(--teal);margin-bottom:12px}
details p{font-size:14px}
details .note,table+.note{margin-top:9px}
details table{margin-top:8px}
ol{padding-left:22px}
li{margin-bottom:6px}
footer{padding:4px 2px 30px}
@media(max-width:850px){
.dual{grid-template-columns:1fr;gap:0}
.meta{font-size:13px;min-width:170px}
.scores th:nth-child(2){width:30%}
.score{grid-template-columns:1fr 53px 55px;gap:4px}
.scores td:first-child{width:auto}
.scores tbody td,th,td{padding:8px 6px}
nav div{gap:14px}
}
@media(max-width:650px){
nav,main{width:94%}
nav{padding:10px 0;flex-wrap:wrap;gap:6px}
nav b{font-size:13px}
nav div{width:100%;font-size:13px}
.lead{display:block;padding:16px 2px}
.lead p{font-size:14px}
.meta{text-align:left;margin-top:6px;font-size:12px}
.meta b{display:inline-block;margin-right:10px}
section,.dual section{padding:15px 12px}
h1{font-size:24px}
h2{font-size:17px}
.heading{align-items:baseline;flex-wrap:wrap;gap:3px 8px}
.heading span{font-size:12px;text-align:left}
.scores tbody td,th,td,.dual th,.dual td{font-size:12px;padding:7px 3px}
.scores th:nth-child(2){text-align:right;width:22%}
.score{display:block}
.score b{display:block}
.bar{display:none}
.scores td:first-child{max-width:125px}
.change div{font-size:12px}
.note,.highlight{font-size:13px}
summary{font-size:14px}
summary span{display:block;margin:2px 0}
}
@media(max-width:360px){.scores td:first-child{max-width:75px;word-break:keep-all}}
@media print{
body{background:white}
nav{display:none}
main{width:100%}
section,details,tr{break-inside:avoid}
}
"""


def fraction(n, d):
    return f"{n}/{d}"


def table(headers, rows, css=""):
    labels = "".join(f'<th scope="col">{name}</th>' for name in headers)
    return f'<table class="{css}"><thead><tr>{labels}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def row(*cells, css=""):
    return f'<tr class="{css}">' + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def scores(results, labels):
    rows = []
    for key, title in labels:
        s = results[key]["summary"]
        rate = s["both"] / s["pairs"]
        bar = (f'<div class="score"><div class="bar" aria-hidden="true">'
               f'<i style="width:{rate:.2%}"></i></div>{fraction(s["both"], s["pairs"])}'
               f'<b>{rate:.1%}</b></div>')
        rows.append(row(title, bar, fraction(s["correct"], s["n"]),
                        fraction(s["FN"], s["FN"] + s["TP"]),
                        fraction(s["FP"], s["FP"] + s["TN"]),
                        css="selected" if key == "selected" else ""))
    return table(["复审方式", "成对正确率", "复审正确", "漏检", "误报"], rows, "scores")


def prompt_log(data):
    chosen, stats = data["selected"], data["run_stats"]
    candidates, dev = data["candidates"], data["dev"]
    rows, text = [], []
    for c, v in zip(candidates, dev, strict=True):
        if c["id"] != v["id"] or c["instruction"] != v["instruction"]:
            raise ValueError("Candidate and validation records differ")
        pick = v["id"] == chosen["id"]
        rows.append(row(esc(v["id"]), esc(v["source"]),
                        fraction(c["summary"]["correct"], c["summary"]["n"]),
                        fraction(v["summary"]["correct"], v["summary"]["n"]),
                        "入选" if pick else "—", css="selected" if pick else ""))
        text.append(f'<p><b>{esc(v["id"])}</b>　{esc(v["instruction"])}</p>')
    return f"""
    <p>共生成 {stats["generations"]} 条指令，合并人工指令并去重后保留 {len(dev)} 条。
    验证集选中 {esc(chosen["id"])}（{esc(chosen["source"])}）。</p>
    {table(["编号", "来源", "搜索集正确", "验证集正确", "结果"], rows)}
    <details><summary>候选指令原文</summary>{"".join(text)}</details>"""


STATUS = {
    "fixed": ("转为正确", "positive"),
    "regressed": ("转为错误", "negative"),
    "retained": ("持续正确", ""),
    "missed": ("持续错误", ""),
}


def changes(result):
    counts = result["counts"]
    net = counts.get("fixed", 0) - counts.get("regressed", 0)
    sizes = "".join(f'<div><b class="{css}">{counts.get(key, 0)}</b>{title}</div>'
                    for key, (title, css) in STATUS.items())
    rows = []
    for item in result["by_topic"]:
        d = item["net"]
        color = "positive" if d > 0 else "negative" if d < 0 else ""
        rows.append(row(esc(item["topic"]), fraction(item["before"], item["stems"]),
                        fraction(item["after"], item["stems"]),
                        f'<b class="{color}">{d:+d}</b>'))
    return f"""
    <div class="dual">
    <section><div class="heading"><h2>隔离复审的逐题变化</h2><span>人工指令 → 入选指令</span></div>
    <div class="change">{sizes}</div>
    <p class="lede">成对正确数 {net:+d} 题，成对正确率 {100*result["delta"]:+.2f} 个百分点</p>
    <p class="note">以题为单位，双侧精确符号检验 p = {result["exploratory_sign_test"]:.3f}。单次小样本结果，尚不足以确认指令带来稳定增益。</p></section>
    <section><div class="heading"><h2>各题型成对正确数</h2><span>隔离复审</span></div>
    {table(["题型", "人工指令", "入选指令", "净变化"], rows)}
    </section></div>"""


def cases(questions, results, result):
    keys = ("manual", "isolated", "selected")
    logs = {key: {r["id"]: r for r in results[key]["records"]} for key in keys}
    labels = {"A": "认可", "B": "纠正"}
    by_stem = {r["stem"]: r["change"] for r in result["by_stem"]}
    html = []
    for first, second in zip(questions[::2], questions[1::2], strict=True):
        stem = first["stem"]
        if first["initial"] == second["initial"] or second["stem"] != stem:
            raise ValueError(f"Unpaired labels for {stem}")
        title, css = STATUS[by_stem[stem]]
        rows = []
        for question in (first, second):
            cells = []
            for key in keys:
                prediction = logs[key][question["id"]]
                if prediction["gold"] != question["gold"]:
                    raise ValueError(f"Reference mismatch for {stem}")
                if prediction["pred"] == question["gold"]:
                    cells.append(labels[prediction["pred"]])
                else:
                    cells.append(f'<b class="negative">{labels[prediction["pred"]]} ×</b>')
            rows.append(row(esc(question["initial"]), labels[question["gold"]], *cells))
        before, after = [esc(logs[k][first["id"]]["math_label"]) for k in keys[1:]]
        html.append(f"""
        <details id="{esc(stem)}"><summary><code>{esc(stem)}</code>
        <b class="{css}">{title}</b>{esc(first["problem"])}
        <span>作答　{esc(first["student"])}</span></summary>
        <p>参考依据　{esc(first["explanation"])}</p>
        <p>隔离复审的数学判断　人工指令判为{before}，入选指令判为{after}。</p>
        {table(["初审标签", "参考动作", "直接复审", "隔离·人工", "隔离·入选"], rows)}
        </details>""")
    return "".join(html)


def lexical_note():
    checks = lexical_check()
    scores = "、".join(fraction(checks[s]["correct"], checks[s]["n"])
                      for s in ("search", "dev", "test", "fresh"))
    return (f"解集题存在措辞线索。事后仅按作答中是否含“仅有”判定，含该词判错，否则判对，"
            f"在搜索、验证、首轮测试和留出集上分别命中 {scores} 题。"
            "该规则未参与指令筛选，不能据此判断模型是否利用了相同线索。")


def render(direct=None, isolated=None):
    direct = direct or latest(False)
    isolated = isolated or latest(True)
    first, second = load_run(direct, False), load_run(isolated, True)
    x, y = first["config"], second["config"]
    shared = ("cases_sha256", "model_sha256", "dspy", "optimizer", "breadth", "depth",
              "temperature", "task_temperature", "seed")
    if any(x[key] != y[key] for key in shared) or x["manual"] != y["first_manual"]:
        raise ValueError("Incompatible model, dataset, manual instruction or search configuration")
    original, results = first["test"], second["test"]
    base, selected = (results[k]["records"] for k in ("isolated", "selected"))
    result = compare(base, selected)
    s = results["manual"]["summary"]
    fn = fraction(s["FN"], s["TP"] + s["FN"])
    n, pairs = s["n"], s["pairs"]
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>数学判题复审的配对评测 | Math Judge Lab</title><style>{STYLE}</style></head><body>
<header><nav><b>MATH JUDGE LAB</b><div>
<a href="#results">留出集结果</a><a href="#method">评测方法</a>
<a href="#runs">指令筛选</a><a href="#records">逐题记录</a>
</div></nav></header>
<main>
<div class="lead"><div><h1>数学判题复审的配对评测</h1>
<p>固定题目和作答，分别给出“正确”和“错误”两种初审标签。两次复审均判定准确，计为成对正确。</p>
</div><div class="meta"><b>Qwen3-0.6B · Q8_0</b>DSPy {esc(y["dspy"])} · COPRO</div></div>
<section id="results">
<div class="heading"><h2>留出集结果</h2><span>{pairs} 道自编题 · {n} 条复审记录</span></div>
{scores(results, [("manual", "直接复审 · 人工指令"), ("isolated", "隔离复审 · 人工指令"), ("selected", "隔离复审 · 入选指令")])}
<p class="highlight">直接复审漏检 {fn} 条错误初审。隔离复审先隐藏初审标签，由模型判断作答正误，再由程序比对标签。仅后两组保持相同的复审流程。</p>
</section>
{changes(result)}
<section id="method">
<div class="heading"><h2>数据与评测方法</h2><span>按题目划分 · 固定参考标签</span></div>
<p>每道题包含题干、作答和预先标注的数学真值。初审标签与真值相符时，复审应输出 A（认可）。两者不符时应输出 B（纠正）。参考真值和验算依据仅供计分及复核使用。</p>
<h3>数据划分</h3>
<p>搜索集、验证集和首轮测试集各含 16 道题。首轮测试后引入隔离复审，复用搜索集和验证集，另编 24 道题用于第二轮测试。每个集合均覆盖运算、等价变形、解集和步骤推导。</p>
<h3>指标定义</h3>
{table(["指标", "分子", "分母"], [
    row("成对正确率", "两次复审均正确的题数", "全部题数"),
    row("复审准确率", "与参考动作一致的条数", "全部复审记录"),
    row("漏检率", "错误初审获认可的条数", "初审错误条数"),
    row("误报率", "正确初审被纠正的条数", "初审正确条数")])}
<p class="note">隔离复审对同一道题只计算一次数学判断。两条复审记录共享该判断，因此两次均正确或两次均错误。成对正确率与复审准确率在这种结构下相等，漏检与误报也成对出现。计分要求每题的两个输出均有效。</p>
<h3>推断范围</h3>
<p>符号检验只使用由错转对、由对转错的题目，检验两个方向等可能的假设。数据为自编题，未按实际作业分布抽样。单模型、单随机种子的结果仅用于比较本次配置，不能估计实际业务收益。实验未评价判定理由、部分得分或弃权。</p>
<p>{lexical_note()}</p>
</section>
<section id="runs">
<div class="heading"><h2>指令生成与验证集筛选</h2><span>模型参数固定</span></div>
<p>两个实验分别从人工指令出发，使用同一个本地模型生成候选并完成复审。COPRO 搜索宽度 {y["breadth"]}，深度 {y["depth"]}，生成温度 {y["temperature"]}，判定温度 {y["task_temperature"]}，种子 {y["seed"]}。程序按复审标签精确匹配计分。</p>
<p>优先选择验证集正确数最多的候选。同分优先保留人工指令，其次比较搜索集得分。测试集不参与选优。</p>
<h3>第一轮 · 直接复审</h3>
<p>模型同时读取题目、作答和初审标签，直接输出复审动作 A 或 B。</p>
{prompt_log(first)}
<h3>首轮测试集 · 16 道题</h3>
{scores(original, [("direct", "基础指令"), ("manual", "人工指令"), ("selected", "入选指令")])}
<p class="note">一律认可初审的策略在每道题上恰好命中一次，复审准确率为 50%，成对正确率为 0%。首轮与第二轮测试集不同，跨轮分数不作差。</p>
<h3>第二轮 · 隔离复审</h3>
<p>模型只读取题目和作答，输出“正确”或“错误”。程序将输出与初审标签比较，一致时认可，不一致时纠正。直接复审的人工指令在同一留出集重测，作为流程对照。</p>
{prompt_log(second)}
<p class="note">直接复审与隔离复审同时改变了模型输入、指令、输出词表和决策规则，无法据此单独估计隐藏初审标签的影响。</p>
</section>
<section id="records">
<div class="heading"><h2>留出集逐题记录</h2><span>× 表示复审动作与参考动作不符</span></div>
<p class="note">状态比较隔离复审的人工指令与入选指令。直接复审使用人工指令。</p>
{cases(second["fresh_questions"], results, result)}
</section>
<footer>直接复审　<code>{esc(direct.name)}</code>　　隔离复审　<code>{esc(isolated.name)}</code>　　<a href="#results">返回结果</a></footer>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct", type=Path, help="completed direct run (defaults to latest)")
    parser.add_argument("--isolated", type=Path, help="completed isolated run (defaults to latest)")
    parser.add_argument("--output", type=Path, default=REPORT)
    parser.add_argument("--check", action="store_true", help="verify output without writing")
    args = parser.parse_args()
    try:
        html = render(args.direct, args.isolated)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    if args.check:
        if args.output.read_text(encoding="utf-8") != html:
            raise SystemExit("Report differs from run data")
        print("Report verified")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(html, encoding="utf-8", newline="\n")
        print("Report written", args.output)


if __name__ == "__main__":
    main()
