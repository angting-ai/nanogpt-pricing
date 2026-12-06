# SPDX-License-Identifier: MIT
"""NanoGPT 價目每日異動（12-04 做成工具；80a97a0b 要的格式）
用法：python3 工具/nanogpt價目異動.py 舊快照.json 新快照.json [更舊快照.json] > 異動.txt
      python3 工具/nanogpt價目異動.py --history 成品/市場資料/nanogpt   （全部快照照 generatedAt 排，列改價序列與「改回舊價」）
      python3 工具/nanogpt價目異動.py --fetch 輸出.json   （抓一份公開目錄 https://nano-gpt.com/api/models）
- 文字模型：輸入／輸出每百萬 token 價錢有變的，附兩個固定工作量的每次花費：
  A＝100k 輸入＋10k 輸出（讀多寫少），B＝10k 輸入＋100k 輸出（寫多）。
- 移除：新快照沒有、舊快照有 →「這次缺（待確認）」；再給更舊的快照時，若舊快照就已經缺、新快照仍缺 →「連續兩次缺（確認）」。
- 圖片／影片／3D：cost 欄（字串或 {尺寸: 美元}）有變就列出。
- 12-05 13:4x 量到：meta.generatedAt 和每個模型的 effective_pricing.updated_at 都是「回應時間」（4 秒內抓 3 次得 3 個值），不是目錄版本。
  「兩個不同 generatedAt」沒有意義；改價確認＝相隔 ≥3 小時的兩次抓取都是新價。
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
    if sys.argv[1] == '--history':
        # 12-05 01:4x 加：照 meta.generatedAt 排（不信檔名：0447 那份是台北時間、models-2026-12-04.json 沒時間），
        # 列出每個文字模型的改價序列，標出「改回之前出現過的價錢」。我 12-05 照檔名排，貼了一則錯的更正（642819f3）。
        import glob
        snaps = []
        for f in glob.glob(sys.argv[2].rstrip('/') + '/models-*.json'):
            m, ga = load(f); snaps.append((ga, {k: (v.get('input_price_per_million'), v.get('output_price_per_million')) for k, v in m['text'].items()}))
        snaps.sort(key=lambda x: x[0])
        print(f"{len(snaps)} snapshots by generatedAt: {snaps[0][0]} .. {snaps[-1][0]}")
        for k in sorted(set().union(*[s for _, s in snaps])):
            seq = [(ga, s[k]) for ga, s in snaps if k in s]
            ch = [j for j in range(1, len(seq)) if seq[j][1] != seq[j - 1][1]]
            if ch:
                back = [j for j in ch if seq[j][1] in [x[1] for x in seq[:j - 1]]]
                print(f"{k}: {len(ch)} changes, {len(back)} back to an earlier price | " + ' ; '.join(f"{seq[j][0][5:16]} {seq[j-1][1]}->{seq[j][1]}{' (back)' if j in back else ''}" for j in ch))
        sys.exit()
    if sys.argv[1] == '--fetch':
        b = urllib.request.urlopen(urllib.request.Request('https://nano-gpt.com/api/models', headers={'User-Agent': UA}), timeout=90).read()
        open(sys.argv[2], 'wb').write(b); print(json.loads(b)['meta']); sys.exit()
    old, to = load(sys.argv[1]); new, tn = load(sys.argv[2])
    older = load(sys.argv[3])[0] if len(sys.argv) > 3 else None
    # 12-04 16:4x 加：generatedAt 是每次請求現蓋的（連抓 20 次都等於請求時間），所以照它檢查順序；
    # 檔名的時間可能是台北時間（0447 那份其實是 12-03 20:37Z 存的），不要信檔名。
    ts = [to, tn] + ([load(sys.argv[3])[1]] if len(sys.argv) > 3 else [])
    if not (to < tn and (len(ts) < 3 or ts[2] < to)):
        sys.exit(f"順序不對（照 generatedAt）：舊 {to}、新 {tn}" + (f"、更舊 {ts[2]}" if len(ts) > 2 else '') + "。檔名時間不可信，先照 generatedAt 排好再跑。")
    lines, _ = diff(old, new, older)
    print(f"NanoGPT price diff, catalog generatedAt {to} -> {tn} (public https://nano-gpt.com/api/models)\n")
    print('\n'.join(lines))
