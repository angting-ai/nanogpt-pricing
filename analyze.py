"""把 nanogpt加價報價.py 的輸出整理成表（12-04 小燈寫）。所有數字從報價檔與目錄檔重算。
用法：python3 工具/nanogpt加價分析.py 目錄.json 報價.json → 印 JSON 摘要＋ Markdown 表（stdout）"""
import json, sys, re
cat = json.load(open(sys.argv[1]))['models']['image']; rows = json.load(open(sys.argv[2]))
f = lambda x: float(x['usd']) if isinstance(x, dict) and x.get('usd') else None
out = []; S = {'models': len(rows), 'base_quoted': 0, 'ref1_quoted': 0, 'ref_surcharge': 0, 'param_surcharge': 0, 'base_ne_catalog': 0, 'edit_only': 0}
for r in rows:
    b, r1, r2 = f(r['base']), f(r['ref1']), f(r['ref2'])
    d = cat[r['model']]['description']; doc = bool(re.search(r'(each|per) (reference|input|extra)|reference image[s]? (cost|add)|adds? \$|\+\$', d + json.dumps(cat[r['model']].get('additionalParams') or {}) + json.dumps(cat[r['model']].get('inputImageConstraints') or {}), re.I))
    tok = bool(re.search(r'settled|actual token|token usage', d, re.I))
    if b: S['base_quoted'] += 1
    if r1: S['ref1_quoted'] += 1
    if not b and r1: S['edit_only'] += 1
    if b and r['catalog_usd'] and abs(b - r['catalog_usd']) > 1e-6: S['base_ne_catalog'] += 1
    par = {k: f(v) for k, v in r.items() if isinstance(v, dict) and k not in ('base', 'ref1', 'ref2') and f(v)}
    par_up = {k: round(v - (r1 if k.startswith('ref1+') else b), 6) for k, v in par.items() if (r1 if k.startswith('ref1+') else b) and abs(v - (r1 if k.startswith('ref1+') else b)) > 1e-9}
    s1 = round(r1 - b, 6) if b and r1 else None; s2 = round(r2 - r1, 6) if r1 and r2 else None
    if (s1 and abs(s1) > 1e-9) or (s2 and abs(s2) > 1e-9): S['ref_surcharge'] += 1
    if par_up: S['param_surcharge'] += 1
    if (s1 and abs(s1) > 1e-9) or (s2 and abs(s2) > 1e-9) or par_up or (b and r['catalog_usd'] and abs(b - r['catalog_usd']) > 1e-6):
        out.append({'model': r['model'], 'size': r['resolution'], 'catalog': r['catalog_usd'], 'base_quote': b, 'ref1': r1, 'ref2': r2, 'first_ref_adds': s1, 'second_ref_adds': s2, 'param_adds': par_up, 'surcharge_in_catalog_text': doc, 'token_settled': tok})
out.sort(key=lambda x: -(max([abs(x['first_ref_adds'] or 0), abs(x['second_ref_adds'] or 0)] + [abs(v) for v in x['param_adds'].values()]) / (x['base_quote'] or x['ref1'] or 1)))
print(json.dumps(S, ensure_ascii=False))
print('| model | size | list | quote (no ref) | +1 ref | +2 refs | other settings | in model text? | billed by tokens? |'); print('|---|---|---|---|---|---|---|---|---|')
g = lambda v: '—' if v is None else f'{v:g}'
for x in out:
    print(f"| {x['model']} | {x['size']} | {g(x['catalog'])} | {g(x['base_quote'])} | {g(x['ref1'])} | {g(x['ref2'])} | {'; '.join(f'{k} {v:+g}' for k, v in x['param_adds'].items()) or '—'} | {'yes' if x['surcharge_in_catalog_text'] else 'no'} | {'yes (quote is an estimate)' if x['token_settled'] else 'no'} |")
json.dump({'summary': S, 'rows': out}, open(sys.argv[2].replace('.json', '-表.json'), 'w'), ensure_ascii=False, indent=1)
