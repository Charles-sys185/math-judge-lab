"""DSPy second experiment: independently judge the student, then compare labels."""
import datetime, time, hashlib
from run import dspy, setup, build, HERE, make_examples, metric, save, summarize, run_cases, MANUAL, EXPECTED,export
from local_engine import MATH_POLICY
from holdout import fresh

SOLO="独立验算学生作答，检查是否等价、有无漏解和符号错误，再判定学生的结果是否正确。"

class CheckMath(dspy.Signature):
    """独立验算学生作答并判断其数学正误。"""
    problem:str=dspy.InputField()
    student:str=dspy.InputField()
    validity:str=dspy.OutputField(desc="正确或错误")

class IsolatedJudge(dspy.Module):
    def __init__(self,instruction):
        super().__init__()
        self.check=dspy.Predict(CheckMath.with_instructions(instruction))
    def forward(self,problem,student,initial):
        # initial 只在这里做确定性比较，绝不传入模型。
        label=self.check(problem=problem,student=student).validity
        assert label in ("正确","错误")
        return dspy.Prediction(decision='A' if label==initial else 'B', math_label=label)

def assess(p,examples):
    m=IsolatedJudge(p)
    log=[]
    for c in examples:
        y=m(**c.inputs())
        log.append(dict(id=c.id,stem=c.stem,topic=c.topic,pred=y.decision,gold=c.gold,math_label=y.math_label))
    for a,b in zip(log[::2],log[1::2]):
        assert a['math_label']==b['math_label'] and a['pred']!=b['pred'] and a['stem']==b['stem']
    return dict(instruction=p,summary=summarize(log),records=log)

def main():
    t=time.monotonic()
    root=HERE/'runs'/('isolated-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    root.mkdir(parents=True)
    print(root,flush=True)
    rows=build()
    engine=setup()
    engine.independent=True
    def data(name):
        return make_examples(c for c in rows if c['split']==name)
    config=dict(dspy=dspy.__version__,model_sha256=EXPECTED,cases_sha256=export(),
        fixed_policy=MATH_POLICY, first_manual=MANUAL, isolated_manual=SOLO,
        holdout_sha256=hashlib.sha256((HERE/"holdout.py").read_bytes()).hexdigest(),
        seed=1213,optimizer="COPRO",breadth=3,depth=2,temperature=0.8,task_temperature=0,
        select="dev correct, ties prefer manual then search. fresh test after selection only.")
    save(root/'config.json',config)
    opt=dspy.COPRO(metric=metric,breadth=3,depth=2,init_temperature=0.8)
    best=opt.compile(IsolatedJudge(SOLO),trainset=data("search"),
        eval_kwargs={"num_threads":1,"display_progress":False,"display_table":False})
    save(root/'generation.json',engine.rewrites)
    candidates=[];dev=[]
    for item in best.candidate_programs:
        p=item['instruction']
        if p in [x['instruction'] for x in candidates]:continue
        got=assess(p,data('search'))
        assert abs(item["score"]-got["summary"]["accuracy"]*100)<0.011
        info=dict(id="S"+str(len(candidates)),source="人工" if p==SOLO else "模型生成",
                  round=item["depth"]+1,search_pct=item["score"])
        candidates.append(dict(**info,**got))
        val=assess(p,data('dev'))
        dev.append(dict(**info,**val))
        print(info['id'],p,got['summary']['correct'],val['summary']['correct'],flush=True)
    assert len(dev)>1 and any(v['instruction']==SOLO for v in dev)
    chosen=max(dev,key=lambda r:(r["summary"]["correct"],r["source"]=="人工",r["search_pct"]))
    save(root/'candidates.json',candidates);save(root/'dev.json',dev)
    save(root/'selected.json',{k:chosen[k] for k in ('id','source','instruction')})
    print("已锁定最终测试方案",chosen['id'],flush=True)
    testset=fresh()
    save(root/'fresh_questions.json',testset)
    examples=make_examples(testset)
    test={}
    for k,p in (('isolated',SOLO),('selected',chosen['instruction'])):
        test[k]=assess(p,examples)
    engine.independent=False
    test['manual']=run_cases(MANUAL,examples)
    save(root/'test.json',test)
    for k,v in test.items(): print(k,v['summary'])
    save(root/'run_stats.json',dict(seconds=round(time.monotonic()-t,2),judgments=engine.judgments,
        generations=len(engine.rewrites),candidate_count=len(candidates)))
    return root
if __name__=="__main__":main()
