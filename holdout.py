"""24 new questions after run 1. Only score after fixing both programs."""
from cases import build
ROWS=[
 ("运算","计算 36÷6+2","8",True,"6+2=8"),
 ("运算","计算 7×(5−3)","32",False,"7乘2为14"),
 ("运算","计算 1/2+1/4","2/6",False,"通分得3/4"),
 ("运算","计算 9−(−4)","13",True,"减负数即加正数"),
 ("运算","计算 1.2×0.5","0.6",True,"1.2的一半是0.6"),
 ("运算","计算 20−4÷2","8",False,"先除后减得18"),
 ("等价","合并同类项 9a−4a+1","5a+1",True,"9减4得5"),
 ("等价","展开 (x−3)(x+3)","x²+9",False,"应为平方差x²−9"),
 ("等价","化简 3(2x+1)−x","5x+1",False,"常数项为3"),
 ("等价","展开 (2y+1)²","4y²+4y+1",True,"交叉项为4y"),
 ("等价","分解因式 a²+4a+4","(a+2)²",True,"完全平方"),
 ("等价","化简 −(2b−5)","−2b−5",False,"常数项为5"),
 ("解集","求 x²=36 的全部实数解","仅有 x=6",False,"漏负根"),
 ("解集","求 (x−2)(x+5)=0 的全部实数解","x=2 或 −5",True,"两个因式为零"),
 ("解集","求 |2x|=8 的全部实数解","仅有 x=−4",False,"漏正根4"),
 ("解集","求 7x=0 的全部实数解","x=0",True,"唯一解0"),
 ("解集","求 x²+1=0 的全部实数解","无实数解",True,"平方不小于0"),
 ("解集","求 6−2x=0 的全部实数解","x=−3",False,"应为3"),
 ("推导","从 −4x<8 推出等价不等式","x<−2",False,"除以负数需换向"),
 ("推导","从 3x+5=20 推出下一步是否合法","3x=15",True,"两边减5"),
 ("推导","从 x/5=4 推出下一步是否合法","x=9",False,"应乘5得20"),
 ("推导","从 4(x−1)=16 推出下一步是否合法","x−1=4",True,"两边除4"),
 ("推导","从 x+8=3 推出下一步是否合法","x=11",False,"应为−5"),
 ("推导","从 x−2≥6 推出等价不等式","x≥8",True,"两边加2"),
]

def fresh():
    assert len({r[1] for r in ROWS})==len(ROWS)==24
    assert not {r[1] for r in ROWS}.intersection(c['problem'] for c in build())
    cases=[]
    for j,(topic,problem,student,truth,why) in enumerate(ROWS,1):
        stem=f"fresh-{j:02}"
        for initial in (True,False):
            cases.append(dict(id=stem+("-T" if initial else "-F"),stem=stem,split="fresh",
                topic=topic,problem=problem,student=student,initial="正确" if initial else "错误",
                gold="A" if truth==initial else "B",truth=truth,explanation=why))
    return cases
