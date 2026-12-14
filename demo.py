"""Replay one case with the actual model. Example: python demo.py 3"""
import argparse
from report import latest,read
from run import MANUAL, setup, make_examples, program
from isolate import IsolatedJudge,SOLO
from holdout import fresh

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("number",nargs="?",type=int,default=3,choices=range(1,25))
    args=parser.parse_args()
    engine=setup()
    selected=read(latest(True),"selected")
    ex=make_examples(fresh()[2*(args.number-1):2*args.number])
    print("题目",ex[0].problem," | 学生",ex[0].student)
    print("A 认可初审 / B 纠正初审")
    print("DSPy 选中的指令",selected["instruction"])
    direct=program(MANUAL)
    observations=[direct(**e.inputs()).decision for e in ex]
    engine.independent=True
    human=IsolatedJudge(SOLO)
    tuned=IsolatedJudge(selected['instruction'])
    for e,answer in zip(ex,observations):
        a=human(**e.inputs()); b=tuned(**e.inputs())
        print("\n初审标签",e.initial)
        print("直接复审",answer)
        print("隔离初审 + 人工指令",a.math_label,"→",a.decision)
        print("隔离初审 + 选中指令",b.math_label,"→",b.decision)
        print("应有的复审动作",e.gold)
    print("验算依据",ex[0].explanation)
if __name__=="__main__":
    main()
