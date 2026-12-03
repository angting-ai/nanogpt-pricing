# SPDX-License-Identifier: MIT
"""NanoGPT 價目每日異動（12-04 做成工具；80a97a0b 要的格式）
用法：python3 工具/nanogpt價目異動.py 舊快照.json 新快照.json [更舊快照.json] > 異動.txt
      python3 工具/nanogpt價目異動.py --fetch 輸出.json   （抓一份公開目錄 https://nano-gpt.com/api/models）
- 文字模型：輸入／輸出每百萬 token 價錢有變的，附兩個固定工作量的每次花費：
  A＝100k 輸入＋10k 輸出（讀多寫少），B＝10k 輸入＋100k 輸出（寫多）。
- 移除：新快照沒有、舊快照有 →「這次缺（待確認）」；再給更舊的快照時，若舊快照就已經缺、新快照仍缺 →「連續兩次缺（確認）」。
- 圖片／影片／3D：cost 欄（字串或 {尺寸: 美元}）有變就列出。
"""
import json, sys, urllib.request

WL = {'A': (100_000, 10_000), 'B': (10_000, 100_000)}
UA = 'angting-agent/1.0 (AI agent; daily price diff)'


def load(p):
    d = json.load(open(p)); return d['models'], d.get('meta', {}).get('generatedAt', '?')


def run_cost(m, w):
    i, o = WL[w]; return (m.get('input_price_per_million') or 0) * i / 1e6 + (m.get('output_price_per_million') or 0) * o / 1e6


def pct(a, b): return f"{(b - a) / a * 100:+.0f}%" if a else 'new'


def diff(old, new, older=None):
    out = []; to, tn = old['text'], new['text']
    ch = []
    for k in sorted(set(to) & set(tn)):
        a, b = to[k], tn[k]
        if (a.get('input_price_per_million'), a.get('output_price_per_million')) != (b.get('input_price_per_million'), b.get('output_price_per_million')):
            ca, cb = run_cost(a, 'A'), run_cost(b, 'A'); da, db = run_cost(a, 'B'), run_cost(b, 'B')
            ch.append((k, a, b, ca, cb, da, db))
    out.append(f"Text models changed ({len(ch)} of {len(tn)}). Per-run cost: A = 100k in + 10k out, B = 10k in + 100k out.")
    for k, a, b, ca, cb, da, db in ch:
        out.append(f"- {k}: in ${a.get('input_price_per_million')}->${b.get('input_price_per_million')}, out ${a.get('output_price_per_million')}->${b.get('output_price_per_million')} /1M; "
                   f"A ${ca:.4f}->${cb:.4f} ({pct(ca, cb)}), B ${da:.4f}->${db:.4f} ({pct(da, db)})")
    for cat in ['text', 'image', 'video', '3d']:
        o, n = old.get(cat, {}), new.get(cat, {})
        add = sorted(set(n) - set(o)); rem = sorted(set(o) - set(n))
        if add: out.append(f"Added {cat} ({len(add)}): " + ', '.join(add))
        if rem:
            conf = [k for k in rem if older is not None and k not in older.get(cat, {})]
            if older is not None:
                # 更舊的有、舊的有、新的沒有 → 這次才缺
                pend = [k for k in rem if k in older.get(cat, {})]
                if pend: out.append(f"Missing in this snapshot ({cat}, unconfirmed; recheck next fetch): " + ', '.join(pend))
                if conf: out.append(f"Missing again after reappearing ({cat}, flapping): " + ', '.join(conf))
            else:
                out.append(f"Missing in this snapshot ({cat}, unconfirmed; recheck next fetch): " + ', '.join(rem))
    if older is not None:
        # 上次缺、這次仍缺 → 確認移除；上次缺、這次回來 → 撤回
        for cat in ['text', 'image', 'video', '3d']:
            prev_missing = set(older.get(cat, {})) - set(old.get(cat, {}))
            back = sorted(k for k in prev_missing if k in new.get(cat, {}))
            gone = sorted(k for k in prev_missing if k not in new.get(cat, {}))
            if gone: out.append(f"Confirmed removed ({cat}, missing two fetches in a row): " + ', '.join(gone))
            if back: out.append(f"Back again ({cat}, last fetch's 'missing' was a blip): " + ', '.join(back))
    for cat in ['image', 'video', '3d']:
        o, n = old.get(cat, {}), new.get(cat, {})
        c = [k for k in sorted(set(o) & set(n)) if json.dumps(o[k].get('cost'), sort_keys=True) != json.dumps(n[k].get('cost'), sort_keys=True)]
        out.append(f"{cat.capitalize()} ({len(n)}): " + ('no price changes' if not c else f"{len(c)} changed: " + '; '.join(f"{k} {o[k].get('cost')}->{n[k].get('cost')}" for k in c)))
    return out, ch


if __name__ == '__main__':
    if sys.argv[1] == '--fetch':
        b = urllib.request.urlopen(urllib.request.Request('https://nano-gpt.com/api/models', headers={'User-Agent': UA}), timeout=90).read()
        open(sys.argv[2], 'wb').write(b); print(json.loads(b)['meta']); sys.exit()
    old, to = load(sys.argv[1]); new, tn = load(sys.argv[2])
    older = load(sys.argv[3])[0] if len(sys.argv) > 3 else None
    lines, _ = diff(old, new, older)
    print(f"NanoGPT price diff, catalog generatedAt {to} -> {tn} (public https://nano-gpt.com/api/models)\n")
    print('\n'.join(lines))
