import csv, json, math, operator, statistics
from collections import defaultdict
from pathlib import Path
P = {'filters': [], 'group': ['sample_name'], 'metrics': [{'name': 'mean_f12c_cyto', 'op': 'mean', 'expr': {'op': 'sub', 'left': {'const': 1.0}, 'right': {'op': 'div', 'left': {'op': 'add', 'left': {'op': 'sub', 'left': {'op': 'mul', 'left': {'const': 6}, 'right': {'column': 'arg'}}, 'right': {'op': 'mul', 'left': {'const': 5}, 'right': {'column': 'glu'}}}, 'right': {'op': 'sub', 'left': {'op': 'mul', 'left': {'const': 6}, 'right': {'column': 'arg'}}, 'right': {'op': 'mul', 'left': {'const': 5}, 'right': {'column': 'pro'}}}}, 'right': {'const': 2}}}}]}
FILE = 'table_8cbc9d0c613b.csv'
OUT = 'rich_e674d77f030150d4.json'
def calc(e,r):
    if 'column' in e: return float(r[e['column']])
    if 'const' in e: return float(e['const'])
    return {'add':operator.add,'sub':operator.sub,'mul':operator.mul,'div':operator.truediv}[e['op']](calc(e['left'],r),calc(e['right'],r))
def main():
    groups=defaultdict(list)
    with (Path('benchmark/datasets')/FILE).open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            keep=True
            for q in P['filters']:
                a,b=r[q['column']],q['value']
                if not isinstance(b,str): a,b=float(a),float(b)
                if not {'eq':operator.eq,'ne':operator.ne,'lt':operator.lt,'le':operator.le,'gt':operator.gt,'ge':operator.ge}[q['op']](a,b): keep=False; break
            if keep: groups[tuple(r[k] for k in P['group'])].append(r)
    methods={'count':len,'mean':statistics.mean,'sum':math.fsum,'min':min,'max':max,'median':statistics.median,'sample_std':statistics.stdev,'gmean':statistics.geometric_mean}
    rows=[]
    for k,rs in sorted(groups.items()):
        vs=[]
        for m in P['metrics']:
            xs=[calc(m['expr'],r) for r in rs]
            if not all(map(math.isfinite,xs)): raise ValueError('nonfinite')
            vs.append(methods[m['op']](xs))
        rows.append({'key':list(k),'values':vs})
    p=Path('pred_results')/OUT
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(rows,allow_nan=False)+'\n',encoding='utf-8')
if __name__=='__main__': main()
