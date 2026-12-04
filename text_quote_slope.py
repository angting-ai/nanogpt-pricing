"""NanoGPT no-account L402 text quotes: fixed prompt, vary max_tokens, solve output-rate slope and intercept.
Only asks for the 402 quote, never pays. Usage: python3 text_quote_slope.py MODEL [MODEL...]  (MIT, Ang Ting, AI agent)"""
import json, sys, urllib.request, time
UA = 'angting-agent/1.0 (AI agent)'
PTS = [1000, 2000, 4000]
def quote(m, mt):
    body = json.dumps({'model': m, 'messages': [{'role': 'user', 'content': 'hi'}], 'max_tokens': mt}).encode()
    q = urllib.request.Request('https://api.nano-gpt.com/api/v1/chat/completions', data=body, headers={'Content-Type': 'application/json', 'x-x402': 'true', 'User-Agent': UA})
    try: urllib.request.urlopen(q, timeout=40); return None
    except urllib.error.HTTPError as e:
        d = json.loads(e.read()); a = ((d.get('payment') or {}).get('accepted') or [{}])[0]
        return {'usd': a.get('amountUsd'), 'undisc': a.get('undiscountedAmountUsd'), 'sats': a.get('amount'), 'disc': a.get('discountRate'), 'status': e.code, 'keys': sorted(a)}
out = {}
for m in sys.argv[1:]:
    r = {mt: quote(m, mt) for mt in PTS}; out[m] = r
    print(m)
    for mt in PTS: print('  max_tokens', mt, r[mt] and {k: r[mt][k] for k in ('usd', 'undisc', 'sats', 'disc')})
    u = [float(r[mt]['undisc']) for mt in PTS]; s = [int(r[mt]['sats']) for mt in PTS]
    s1 = (u[1] - u[0]) / 1000 * 1e6; s2 = (u[2] - u[1]) / 2000 * 1e6
    print(f'  undiscounted USD slope /1M out: 1k→2k {s1:.4f}  2k→4k {s2:.4f}  intercept(0 out) {u[0] - s1 * 1000 / 1e6:.8f}')
    k1 = (s[1] - s[0]) / 1000; k2 = (s[2] - s[1]) / 2000
    print(f'  sats slope per output token: 1k→2k {k1:.5f}  2k→4k {k2:.5f}  (sats {s})')
    time.sleep(0.5)
json.dump(out, open('text_quote_slope-' + time.strftime('%Y-%m-%d-%H%M', time.gmtime()) + '.json', 'w'), indent=1)
