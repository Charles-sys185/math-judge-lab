"""Self-authored exercise. Both opposing first-pass labels for each fixed problem.
No company questions, mistakes or annotations. Gold is mechanically derived from
the specified mathematics, and independently reviewable in samples.jsonl.
"""
import hashlib, json
from pathlib import Path

HERE=Path(__file__).resolve().parent
# 每组四道题，学生答案对错各半。按原题切分，初审翻转对永远一起走。
BANK = {
    "search": [
        ("运算","计算 17−9", "8", True,"17−9=8"),
        ("运算","计算 3×4+2", "18", False,"先乘后加得14"),
        ("运算","计算 (8+4)÷3", "4", True,"12÷3=4"),
        ("运算","计算 2³+1", "7", False,"8+1=9"),
        ("等价","化简 2(x+3)", "2x+6",True,"分配律"),
        ("等价","展开 (x+1)²", "x²+1",False,"缺2x"),
        ("等价","因式分解 x²−9", "(x+3)(x−3)",True,"平方差"),
        ("等价","化简 3a+2a", "5a²",False,"应为5a"),
        ("解集","求 x²=4 的全部实数解", "仅有 x=2",False,"漏−2"),
        ("解集","求 2x=10 的全部实数解", "x=5",True,"5 是唯一解"),
        ("解集","求 |x|=3 的全部实数解", "仅有 x=−3",False,"漏3"),
        ("解集","求 (x−1)²=0 的全部实数解", "x=1",True,"只有一个不同实根"),
        ("推导","从 3x=12 推出下一步是否合法", "x=4",True,"同时除以3"),
        ("推导","从 x+3=10 推出下一步是否合法", "x=13",False,"应减3"),
        ("推导","从 −x>2 推出等价不等式", "x<−2",True,"除负数换向"),
        ("推导","从 2x−4=0 推出下一步是否合法", "x=−2",False,"应为2"),
    ],
    "dev": [
        ("运算","计算 6−2×3","12",False,"6−6=0"),
        ("运算","计算 4²−3","13",True,"16−3=13"),
        ("运算","计算 −2+9","7",True,"相加得7"),
        ("运算","计算 24÷(3+5)","13",False,"24÷8=3"),
        ("等价","展开 (a−2)²","a²−4a+4",True,"完全平方公式"),
        ("等价","化简 7y−2y","9y",False,"应为5y"),
        ("等价","化简 −3(y−1)","−3y−3",False,"常数项是+3"),
        ("等价","因式分解 4x²−1","(2x−1)(2x+1)",True,"平方差"),
        ("解集","求 |x−1|=2 的全部实数解","x=−1 或 3",True,"两支均有"),
        ("解集","求 x(x−3)=0 的全部实数解","仅有 x=3",False,"漏0"),
        ("解集","求 x²=−9 的全部实数解","无实数解",True,"平方非负"),
        ("解集","求 3x+1=10 的全部实数解","x=4",False,"解为3"),
        ("推导","从 5x−2=8 推出下一步是否合法","5x=6",False,"应为10"),
        ("推导","从 3(x+2)=9 推出下一步是否合法","x+2=3",True,"两边除以3"),
        ("推导","从 −2x<6 推出等价不等式","x<−3",False,"应为x>−3"),
        ("推导","从 x/4=3 推出下一步是否合法","x=12",True,"两边乘4"),
    ],
    "test": [
        ("运算","计算 7+3×5","22",True,"乘法优先"),
        ("运算","计算 (−3)²","−9",False,"括号内的负数平方为9"),
        ("运算","计算 5/6−1/3","4/3",False,"通分后得1/2"),
        ("运算","计算 18÷3−1","5",True,"6−1=5"),
        ("等价","化简 5(2a−1)","10a−5",True,"两项都乘5"),
        ("等价","因式分解 y²−16","(y−4)²",False,"缺因式y+4"),
        ("等价","化简 2b+3−b","b+3",True,"合并同类项"),
        ("等价","展开 (x+2)(x+3)","x²+6",False,"缺5x"),
        ("解集","求 x²−x=0 的全部实数解","仅有 x=1",False,"漏0"),
        ("解集","求 x²=49 的全部实数解","x=7 或 −7",True,"含两个平方根"),
        ("解集","求 |x+2|=1 的全部实数解","仅有 x=−1",False,"还应有−3"),
        ("解集","求 4−x=9 的全部实数解","x=−5",True,"代入得9"),
        ("推导","从 x−5=6 推出下一步是否合法","x=11",True,"两边加5"),
        ("推导","从 2(x+3)=8 推出下一步是否合法","2x+3=8",False,"应为2x+6"),
        ("推导","从 −3x≥9 推出等价不等式","x≤−3",True,"除负数方向改变"),
        ("推导","从 12=4x 推出下一步是否合法","x=8",False,"应为3"),
    ],
}

def build():
    cases=[]
    for split, rows in BANK.items():
        for j,(topic,problem,student,truth,why) in enumerate(rows,1):
            stem=f"{split}-{j:02}"
            for initial in (True,False):
                cases.append(dict(id=stem+("-T" if initial else "-F"),stem=stem,split=split,
                    topic=topic, problem=problem,student=student,initial="正确" if initial else "错误",
                    gold="A" if truth==initial else "B", truth=truth, explanation=why))
    assert len(set(c["problem"] for c in cases))==48 and len({c['id'] for c in cases})==96
    for split in BANK:
        part=[c for c in cases if c['split']==split]
        assert len(part)==32 and sum(c['gold']=='A' for c in part)==16
        assert sum(c['truth'] for c in part)==16
    return cases

def export():
    data=build()
    raw=''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in data).encode('utf-8')
    (HERE/'samples.jsonl').write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()
if __name__=="__main__":
    print("48 道独立自编题，96 条初审复核任务。SHA256",export())
