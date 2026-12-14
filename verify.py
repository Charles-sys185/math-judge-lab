"""Recompute every reported score, selection, grouping and answer label without an LLM."""
from collections import Counter
from pathlib import Path
import hashlib,json
from cases import build
from holdout import fresh
from report import BASE, latest, read

def check_run(iso):
    folder=latest(iso)
    cfg=read(folder,"config")
    raw=(BASE/'samples.jsonl').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==cfg["cases_sha256"]
    assert [json.loads(x) for x in raw.decode('utf-8').splitlines()]==build()
    data={c['id']:c for c in build()+fresh()}
    assert len(data)==144 and len(set(c['problem'] for c in data.values()))==72
    for v in data.values():
        assert (v['gold']=='B')==((v['initial']=='正确')!=v['truth'])
    if iso:
        assert read(folder,"fresh_questions")==fresh()
    def check(record,split):
        log=record["records"];s=record["summary"]
        assert len(log)==len({x['id'] for x in log})==s["n"]==sum(c['split']==split for c in data.values())
        hits=Counter()
        for x in log:
            v=data[x['id']]
            assert split==v['split'] and x['gold']==v['gold'] and x['stem']==v['stem']
            assert x['pred'] in ('A','B')
            if 'math_label' in x:
                assert (x['pred']=='A')==(x['math_label']==v['initial'])
            hits[x['stem']]+=int(x['gold']==x['pred'])
        assert sum(hits.values())==s["correct"] and len(hits)==s['pairs']
        assert sum(v==2 for v in hits.values())==s['both']
        for gold,pred,key in [('A','A','TN'),('A','B','FP'),('B','B','TP'),('B','A','FN')]:
            assert s[key]==sum(v['gold']==gold and v['pred']==pred for v in log)
        assert s['fnr']==s['FN']/(s['TP']+s['FN'])
        assert s['fpr']==s['FP']/(s['FP']+s['TN'])
    for r in read(folder,'candidates'):
        check(r,'search')
    dev=read(folder,'dev')
    for r in dev:check(r,'dev')
    selected=read(folder,'selected')
    assert selected['id']==max(dev,key=lambda r:(r['summary']['correct'],r['source']=='人工',r['search_pct']))['id']
    results=read(folder,'test')
    assert results['selected']['instruction']==selected['instruction']
    for r in results.values():check(r,'fresh' if iso else 'test')
    print(folder.name, "通过",selected['id'],results['selected']['summary']['correct'])
if __name__=='__main__':
    for is_isolated in [False,True]:check_run(is_isolated)
