"""A small, reproducible DSPy COPRO experiment. All model calls stay on this PC."""
from pathlib import Path
import argparse, datetime, json, time
from collections import Counter
from cases import HERE, build, export
from local_engine import dspy, setup, POLICY
from download_model import EXPECTED

# 只复现标签复核任务。这两句是教学重构，均非实习提示词原文。
DIRECT="检查初审给学生的数学答案判得对不对。"
MANUAL="先独立验算学生作答，检查等价变形、漏解与符号，再将你的判断与初审标签对照，确认初审是否准确。"

class StepAudit(dspy.Signature):
    """检查初审给学生的数学答案判得对不对。"""
    problem: str = dspy.InputField()
    student: str = dspy.InputField()
    initial: str = dspy.InputField()
    decision: str = dspy.OutputField(desc="A 认可初审，B 纠正初审")

def program(p):
    return dspy.Predict(StepAudit.with_instructions(p))

def metric(example,pred,trace=None):
    # 人工编写的教学参考仅进入评分器。
    return float(example.gold == pred.decision)

def make_examples(cases):
    return [dspy.Example(**x).with_inputs("problem","student","initial") for x in cases]

def summarize(logs):
    counts=Counter()
    groups={}
    for r in logs:
        positive=r['gold']=='B'
        y=r['pred']=='B'
        ok=r['gold']==r['pred']
        counts[("TP" if y else "FN") if positive else ("FP" if y else "TN")]+=1
        groups.setdefault(r["stem"],[]).append(ok)
    tp,tn,fp,fn=[counts[k] for k in ('TP','TN','FP','FN')]
    assert all(len(g)==2 for g in groups.values()) and len(logs)==tp+tn+fp+fn
    return dict(n=len(logs),correct=tp+tn,accuracy=(tp+tn)/len(logs),TP=tp,TN=tn,FP=fp,FN=fn,
        both=sum(all(g) for g in groups.values()),pairs=len(groups),fpr=fp/(fp+tn),fnr=fn/(tp+fn))

def run_cases(p,examples):
    case_program=program(p)
    records=[]
    for ex in examples:
        pred=case_program(**ex.inputs()).decision
        assert pred in ('A','B')
        records.append(dict(id=ex.id,stem=ex.stem,topic=ex.topic,pred=pred,gold=ex.gold))
    return dict(instruction=p,summary=summarize(records),records=records)

def save(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding="utf8")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--lesson',action="store_true",help="只在搜索集上演示一道双标签题")
    args=parser.parse_args()
    start=time.monotonic()
    engine=setup()
    rows=build()
    def split(name):
        return make_examples([r for r in rows if r["split"]==name])
    if args.lesson:
        lesson=split("search")[16:18]
        for ex in lesson:
            print(ex.problem,ex.student,"初审说",ex.initial," | 标准",ex.gold," | Judge",program(MANUAL)(**ex.inputs()).decision)
        return

    out=HERE/"runs"/datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    out.mkdir(parents=True,exist_ok=False)
    print("保存目录",out, flush=True)
    config=dict(dspy=dspy.__version__,model_sha256=EXPECTED,cases_sha256=export(),fixed_policy=POLICY,
        direct=DIRECT,manual=MANUAL,seed=1213,optimizer="COPRO",breadth=3,depth=2,temperature=0.8,task_temperature=0,
        metric="mean exact match of A/B; use search only to compile; dev accuracy then manual preference then search score. test locked until chosen")
    save(out/"config.json",config)
    print("1 / 搜索集 32 条。COPRO 从人工指令出发，生成指令并实际评分。",flush=True)
    opt=dspy.COPRO(metric=metric,breadth=3,depth=2,init_temperature=0.8)
    result=opt.compile(program(MANUAL),trainset=split("search"),
        eval_kwargs={"num_threads":1,"display_progress":False,"display_table":False})
    save(out/"generation.json",engine.rewrites)
    candidates=[]
    for item in result.candidate_programs:
        p=item["instruction"]
        if p in [c['instruction'] for c in candidates]:continue
        runs=run_cases(p,split("search"))
        assert abs(item["score"]-runs["summary"]["accuracy"]*100)<0.011
        candidates.append(dict(id="P"+str(len(candidates)),source="人工" if p==MANUAL else "模型生成",
            round=item["depth"]+1,search_pct=item["score"],**runs))
    assert MANUAL in [x["instruction"] for x in candidates]
    assert len(candidates)>1
    save(out/"candidates.json",candidates)
    print("2 / 验证集 32 条。选准确率最高者，同分优先人工基线，再按搜索集表现。",flush=True)
    dev=[]
    for item in candidates:
        v=run_cases(item['instruction'],split("dev"))
        dev.append(dict(id=item['id'],source=item['source'],search_pct=item['search_pct'],**v))
        print(item['id'],item["source"],"搜索",item["search_pct"],"验证",v['summary']['correct'],"/ 32",flush=True)
    selected=max(dev,key=lambda r:(r["summary"]["correct"],r["source"]=="人工",r["search_pct"]))
    save(out/"dev.json",dev)
    save(out/"selected.json",dict(id=selected['id'],instruction=selected['instruction'],source=selected['source']))
    print("锁定",selected['id'],selected['instruction'],flush=True)
    print("3 / 独立测试集 32 条。基础指令、人工指令和选中指令各评同一批样本。",flush=True)
    test={}
    for name,p in (("direct",DIRECT),("manual",MANUAL),("selected",selected['instruction'])):
        test[name]=run_cases(p,split("test"))
        print(name,test[name]["summary"],flush=True)
    save(out/"test.json",test)
    save(out/"run_stats.json",dict(seconds=round(time.monotonic()-start,2),judgments=engine.judgments,
        generations=len(engine.rewrites),candidate_count=len(candidates)))
    print("完成。结果仅代表自编教学样本。")
    return out
if __name__=="__main__":
    main()
