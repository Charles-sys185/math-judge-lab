"""Replay one case with the actual model. Example: python demo.py 3"""
import argparse
from verify import latest, load_run
from run import MANUAL, setup, make_examples, program
from isolate import IsolatedJudge,SOLO
from holdout import fresh

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("number",nargs="?",type=int,default=3,choices=range(1,25))
    args=parser.parse_args()
    selected = load_run(latest(True), isolated=True)["selected"]
    engine=setup()
    ex=make_examples(fresh()[2*(args.number-1):2*args.number])
    print("题目",ex[0].problem," | 作答",ex[0].student)
    print("A 认可初审 / B 纠正初审")
    print("验证集入选指令",selected["instruction"])
    direct=program(MANUAL)
    observations=[direct(**e.inputs()).decision for e in ex]
    engine.independent=True
    human=IsolatedJudge(SOLO)
    tuned=IsolatedJudge(selected['instruction'])
    for e,answer in zip(ex,observations):
        a=human(**e.inputs()); b=tuned(**e.inputs())
        print("\n初审标签",e.initial)
        print("直接复审",answer)
        print("隔离复审 · 人工指令",a.math_label,"→",a.decision)
        print("隔离复审 · 入选指令",b.math_label,"→",b.decision)
        print("参考动作",e.gold)
    print("验算依据",ex[0].explanation)
if __name__=="__main__":
    main()
