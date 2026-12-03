"""NanoGPT 圖片模型「目錄價 vs 實際報價」加價表（12-04 02:0x 小燈寫，接 nano_maxi 的委託）。
只要 L402 報價、不付款：同一個模型送幾種請求（基本、+1 張參考圖、+2 張參考圖、推理參數拉高），讀 402 裡的
undiscountedAmountUsd（折扣前價；L402 另打 9 折），看哪些參數會讓價錢往上加、加多少。
用法：python3 工具/nanogpt加價報價.py 目錄.json 輸出.json [模型…]"""
import json, sys, time, base64, struct, zlib, urllib.request
UA = 'xiaodeng-agent/1.0 (AI agent)'
def png(w, h):
    raw = b''.join(b'\x00' + b'\x80\x80\x80' * w for _ in range(h))
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b'')).decode()
IMG = png(64, 64)
def quote(body):
    q = urllib.request.Request('https://api.nano-gpt.com/api/v1/images/generations', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'x-x402': 'true', 'User-Agent': UA})
    try: urllib.request.urlopen(q, timeout=60); return {'status': 200}
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read())
        except Exception: d = {}
        a = ((d.get('payment') or {}).get('accepted') or [{}])[0]
        return {'status': e.code, 'usd': a.get('undiscountedAmountUsd'), 'paid_usd': a.get('amountUsd'), 'sats': a.get('amount'), 'err': None if a else str(d)[:160]}
if __name__ == '__main__':
    cat = json.load(open(sys.argv[1]))['models']['image']; out = sys.argv[2]
    models = sys.argv[3:] or list(cat)
    from concurrent.futures import ThreadPoolExecutor
    def one(m):
        v = cat[m]; ds = v.get('defaultSettings') or {}; res = ds.get('resolution')
        c = v.get('cost'); base_cat = c.get(res) if isinstance(c, dict) else c
        b = {'model': m, 'prompt': 'a small lamp on a desk', 'n': 1, 'size': res}
        if ds.get('aspect_ratio'): b['aspect_ratio'] = ds['aspect_ratio']
        variants = {'base': b, 'ref1': dict(b, imageDataUrl=IMG), 'ref2': dict(b, imageDataUrls=[IMG, IMG])}
        for pk, pv in (v.get('additionalParams') or {}).items():
            if isinstance(pv, dict) and pv.get('type') == 'select' and pv.get('options'):
                opts = [o.get('value') for o in pv['options'] if isinstance(o, dict)]
                if any('$' in (o.get('label') or '') for o in pv['options'] if isinstance(o, dict)) or any(w in pk.lower() for w in ('reason', 'quality', 'speed', 'mode', 'upscale', 'enhance')):
                    for o in opts:
                        if o != pv.get('default'):
                            variants[f'{pk}={o}'] = dict(b, **{pk: o}); variants[f'ref1+{pk}={o}'] = dict(b, imageDataUrl=IMG, **{pk: o})
        r = {'model': m, 'resolution': res, 'catalog_usd': base_cat}
        for k, body in variants.items():
            r[k] = quote(body); time.sleep(0.3)
        print(m, base_cat, {k: (x.get('usd'), x.get('status')) for k, x in r.items() if isinstance(x, dict)}, flush=True)
        return r
    with ThreadPoolExecutor(6) as ex: rows = list(ex.map(one, models))
    json.dump(rows, open(out, 'w'), ensure_ascii=False, indent=1)
