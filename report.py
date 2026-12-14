"""Render observed runs to a single offline study page, using no JS or CDN."""
import json
from html import escape as esc
from pathlib import Path

BASE=Path(__file__).resolve().parent
def read(folder, name):
    return json.loads((folder/(name+'.json')).read_text(encoding="utf8"))
def latest(independent):
    return sorted(p for p in (BASE/'runs').iterdir() if p.is_dir() and p.name.startswith("isolated-")==independent and (p/'run_stats.json').is_file())[-1]

style="""
:root{--ink:#152f3c;--muted:#49616c;--t:#07675b;--hint:#e3f4ed;--line:#d6e3df;--warn:#903813}
*{box-sizing:border-box}body{font:16px/1.78 "Microsoft YaHei","PingFang SC",sans-serif;color:var(--ink);margin:0;background:#f1f5f4}
main{max-width:920px;margin:0 auto;padding:24px 18px 70px}header{background:#123544;color:white;padding:32px 28px;border-radius:20px}
header span,section>small{font-weight:700;letter-spacing:1.4px;color:var(--t);font-size:13px}
header span{color:#90e8d3}header p{margin-bottom:0;color:#d2e7e9}h1,h2,h3{line-height:1.42;margin:.45em 0 .5em}
h1{font-size:clamp(26px,4.2vw,36px)}h2{font-size:23px}h3{font-size:18px}section{background:white;margin-top:17px;padding:26px;border-radius:18px;border:1px solid var(--line)}
p{margin:.5em 0 1em}a{color:#03675d}nav{display:flex;flex-wrap:wrap;gap:6px 19px;padding:14px 3px 0}nav a{font-size:14px;font-weight:bold;text-decoration:none}
aside,blockquote{margin:13px 0;padding:14px 18px;border-radius:8px;background:var(--hint);border-left:4px solid var(--t)}
.warn{background:#fff1e6;border-color:#b45121;color:var(--warn)}.s{font-size:14px;color:var(--muted)}.em{color:var(--t);font-weight:bold}
details{border:1px solid var(--line);margin:10px 0;border-radius:9px;padding:10px 14px}
summary{cursor:pointer;font-weight:bold}details[open]>summary{color:var(--t);margin-bottom:9px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}.grid>div{padding:14px 16px;background:#f2f6fa;border-radius:10px}
.grid strong{display:block;font-size:19px;color:#124861}
table{border-collapse:collapse;width:100%;font-size:14px;margin:12px 0}td,th{padding:8px 6px;text-align:center;font-variant-numeric:tabular-nums;border-bottom:1px solid var(--line)}
th{background:#eaf1f3;color:#26495b}td:first-child{text-align:left}tr.chosen{background:var(--hint)}
code,pre{font-family:Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere}pre{background:#163440;color:#e2fcf9;font-size:14px;border-radius:10px;padding:16px}
.rail{display:flex;align-items:stretch;gap:6px;flex-wrap:wrap}.rail>div{flex:1;min-width:120px;text-align:center;background:#eaf1f3;padding:10px 4px;border-radius:8px}
.rail b{display:block;color:var(--t)}footer{margin:20px 6px}li{margin-bottom:6px}
@media(max-width:590px){main{padding:12px 8px 45px}section,header{padding:17px 13px}.grid{grid-template-columns:1fr}td,th{padding:7px 2px;font-size:12px}h2{font-size:20px}details{padding:10px}.rail>div{min-width:44%;font-size:14px}nav{gap:8px 13px}nav a{font-size:13px}}
"""
def prompt_log(folder):
    chosen=read(folder,'selected')['id']
    stats=read(folder,'run_stats')
    result=f'<p>生成 {stats["generations"]} 次，去除重复后，连同人工起点共 {stats["candidate_count"]} 条指令。按验证集答对数选优，同分先留人工版，再看搜索分。</p>'
    result+='<table><thead><tr><th>指令</th><th>来源</th><th>搜索 /32</th><th>验证 /32</th><th>锁定</th></tr></thead><tbody>'
    cand=read(folder,'candidates')
    items=read(folder,'dev')
    for c,v in zip(cand,items):
        assert c['id']==v['id'] and c['instruction']==v['instruction']
        pick=c['id']==chosen
        result+=f'<tr class="{"chosen" if pick else ""}"><td>{v["id"]}</td><td>{v["source"]}</td><td>{c["summary"]["correct"]}</td><td>{v["summary"]["correct"]}</td><td>{"✓" if pick else ""}</td></tr>'
    result+='</tbody></table><details><summary>每条候选 Prompt 到底改了什么？</summary>'
    for v in items:result+=f'<p><b>{v["id"]} · {v["source"]}</b>　{esc(v["instruction"])}</p>'
    result+='</details>'
    return result
def scores(folder,names):
    t=read(folder,'test')
    s='<table><thead><tr><th>复审方式</th><th>标签一致</th><th>漏检</th><th>误报</th><th>整对正确</th></tr></thead><tbody>'
    for k,name in names:
        a=t[k]['summary']
        s+=f'<tr><td>{name}</td><td>{a["correct"]}/{a["n"]}</td><td>{a["FN"]}/{a["TP"]+a["FN"]}</td><td>{a["FP"]}/{a["TN"]+a["FP"]}</td><td>{a["both"]}/{a["pairs"]}</td></tr>'
    return s+'</tbody></table>'
def mistakes(folder):
    t=read(folder,"test")
    q=read(folder,'fresh_questions')
    a=['<p class="s">每题两行只换初审标签。缺少理由或信息不足的样本不属于本次练习。</p>']
    for start in range(0,len(q),2):
        c=q[start]
        title=f'{start//2+1:02d}　{esc(c["problem"])}　·　学生写 {esc(c["student"])}'
        a.append(f'<details><summary>{title}</summary><p>验算依据　{esc(c["explanation"])}</p>')
        a.append("<table><tr><th>初审说</th><th>应当</th><th>直接复审</th><th>隔离人工版</th><th>隔离选中版</th></tr>")
        for ix in [start,start+1]:
            g=q[ix]
            a.append(f'<tr><td>{g["initial"]}</td><td>{"认可" if g["gold"]=="A" else "纠正"}</td>')
            for key in ('manual','isolated','selected'):
                r=t[key]['records'][ix]
                assert r['id']==g['id'] and r['gold']==g['gold']
                a.append(f'<td>{"认可" if r["pred"]=="A" else "纠正"}{" ✓" if r["pred"]==r["gold"] else " ×"}</td>')
            a.append('</tr>')
        a.append('</table></details>')
    return ''.join(a)

def render():
    x=latest(False);y=latest(True)
    s=read(y,'test')
    a,b,c=(s[k]['summary'] for k in ('manual','isolated','selected'))
    changes={'gain':[], 'loss':[]}
    for ix in range(0,len(s['isolated']['records']),2):
        before,after=[s[k]['records'][ix] for k in ('isolated','selected')]
        if before['pred']!=after['pred']:
            changes['gain' if after['pred']==after['gold'] else 'loss'].append(f'{ix//2+1:02d}')
    nfix=len(changes['gain']); nbroke=len(changes['loss'])
    desc="保留人工起点" if read(y,'selected')['source']=="人工" else "选中模型生成的指令"
    p=f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>数学判题复审 · DSPy 实验手册</title><style>{style}</style></head><body><main>
<header><span>大模型评测实操　/　01 · JUDGE</span>
<h1>学生答错了，复审要报警吗？</h1>
<p>用真实运行结果学会定义 Judge、优化提示词、检查漏检。自编题 · 本地 Qwen3-0.6B Q8 · DSPy 3.5.0 COPRO</p></header>
<nav><a href="#start">先做一题</a><a href="#loop">优化方法</a><a href="#one">第一轮</a><a href="#two">第二轮</a><a href="#cases">逐题查看</a><a href="#speak">面试表达</a></nav>
<section id="start"><small>01　先当一次复审员</small><h2>求 x² = 4 的全部实数解</h2><p>学生给出的最终答案是「只有 x = 2」。请先自己判断，再分别展开两种初审意见。</p>
<div class="grid"><div><strong>初审说学生答对</strong><details><summary>认可还是纠正？</summary>纠正。还缺 −2。初审放过了学生的错误，复审应报警。</details></div><div><strong>初审说学生答错</strong><details><summary>认可还是纠正？</summary>认可。初审已经指出学生答案错误，复审不需要报警。</details></div></div>
<aside>复审要判断「初审有没有批错」。A 意味着认可初审，B 意味着纠正初审。两条记录的学生答案完全一样，但正确的复审决定必须相反。</aside>
<p class="s">这是单条评价（Pointwise）。模型每次只看到一份作答或初审。正反成对是数据设计，与让模型在两个答案中二选一的偏好评测不同。本实验只核验标签，未评价初审理由、部分得分或弃权。</p></section>
<section id="loop"><small>02　把改提示词写成程序</small><h2>人工定任务，DSPy 搜索表达方式</h2>
<div class="rail"><div><b>Signature</b>输入和输出</div><div><b>Example</b>练习题与参考标签</div><div><b>Metric</b>逐条判断是否命中</div><div><b>COPRO</b>生成与评估新指令</div></div>
<ol><li>自编运算、等价变形、解集和步骤推导四类题。给同一学生答案分别配「正确」「错误」两个初审标签。</li><li>按原题分组。搜索、验证、首轮测试各 16 题，每组 32 条。人工定义数学真值，程序得到应该认可还是纠正的参考标签，参考标签不进入模型输入。</li><li>COPRO 第一轮生成两条指令，和人工版一起在搜索集计分。第二轮依据前轮指令和分数再生成三条。生成和评审用同一台本地小模型，计分由 Python 完成。</li><li>验证集选优后锁定版本。测试集只做最终验收。第二轮改结构后，使用另编的 24 题、48 条做新测试。</li></ol>
<pre>def metric(example, pred, trace=None):
    return float(example.gold == pred.decision)

opt = dspy.COPRO(metric=metric, breadth=3, depth=2,
                 init_temperature=0.8)
compiled = opt.compile(program, trainset=search)</pre>
<p class="s">节选说明，完整程序见 run.py 与 isolate.py。用自定义中文适配器固定标签含义和输出前缀，优化指令。推理温度为 0，语法约束为单个标签。模型参数始终冻结。</p></section>
<section id="one"><small>03　实验一</small><h2>直接向模型展示初审标签</h2>
<p>模型同时收到题目、学生答案和初审结论，输出 A 或 B。基础版直接问是否批错，人工版要求先验算再对照。候选指令从人工版出发。</p>
{prompt_log(x)}
<h3>第一批测试 · 16 道题</h3>{scores(x,[('direct','直接提问'),('manual','人工指令'),('selected','验证选中')])}
<aside class="warn">复核下一题前，先检查漏检。一个永远认可初审的 Judge，在这批正负平衡的题里也能得到 50%。</aside>
<p class="s">一致率的分母是所有复核任务。漏检分母是初审确实批错的条数，误报分母是初审批对的条数。整对正确要求同一原题的两次复核都正确。两条记录相关，不能视作两道独立数学题。</p></section>
<section id="two"><small>04　实验二</small><h2>让模型在验算时看不到初审标签</h2>
<p>先由模型判断学生作答的数学正误。随后 Python 对比其判断与初审标签。这是模型判题与程序比对结合的复审流程。相同的学生作答只验算一次。</p>
<pre>label = self.check(problem=problem, student=student).validity
decision = "A" if label == initial else "B"</pre>
{prompt_log(y)}
<h3>新测试 · 24 道题，三组同题比较</h3>{scores(y,[('manual','直接复审'),('isolated','隔离人工版'),('selected','隔离选中版')])}
<aside>验证集{desc}。在同一批新题上，直接复审与隔离人工版相差 {b["correct"]-a["correct"]:+d} 条，隔离选中版相比隔离人工版相差 {c["correct"]-b["correct"]:+d} 条。前者包含拆解任务与改输出的影响，后者才是同结构的指令对比。</aside>
<div class="grid"><div><strong>修复 {nfix} 道</strong>题号　{' / '.join(changes['gain']) or '无'}</div><div><strong>新增错误 {nbroke} 道</strong>题号　{' / '.join(changes['loss']) or '无'}</div></div>
<p>同结构下的成对正确率由 {b['both']}/{b['pairs']}（{b['both']/b['pairs']:.1%}）变为 {c['both']}/{c['pairs']}（{c['both']/c['pairs']:.1%}），净变化 {nfix-nbroke:+d} 题。</p>
<p class="s">隔离后两个相反的初审标签一定得到相反的处理，因此每组可能两次都对，也可能都错。两条复核共享一次数学验算，报告时以 24 道题为单位。样本小，单模型、单次搜索，不外推真实业务收益。</p></section>
<section id="cases"><small>05　你来查错</small><h2>展开 24 道题，对比每个版本</h2>{mistakes(y)}</section>
<section id="speak"><small>06　复盘</small><h2>面试官问「是自己手调的吗？」</h2>
<p>实习时我用固定对照集和错例分析手动迭代复审提示词。后来我用自编数学题做了独立的 DSPy 复现实验，通过 COPRO 生成和筛选指令，按原题隔离搜索、验证和测试数据。我还对照了直接复审与先独立验算再由程序比对两种方法，分开看漏检、误报和成对正确率。</p>
<p>如果被问到自动优化有没有用，先说验证集选了谁，再报同一结构下的测试结果。固定集上的实习数据和这里的合成实验分开讲。</p>
<p class="s">完整实习模板未取得，人工版为教学重构。实验没有调用公司模型或使用公司数据。记录编号为 {esc(x.name)} 与 {esc(y.name)}。</p></section>
<footer class="s">进一步阅读　<a href="https://github.com/stanfordnlp/dspy">DSPy</a>　<a href="https://huggingface.co/Qwen/Qwen3-0.6B-GGUF">Qwen3 模型卡</a>　<a href="https://arxiv.org/abs/2306.05685">LLM-as-a-Judge 论文</a></footer>
</main></body></html>"""
    (BASE/'Judge实验手册.html').write_text(p,encoding='utf8')
    print('已生成 Judge实验手册.html', x.name,y.name)
if __name__=="__main__":render()
