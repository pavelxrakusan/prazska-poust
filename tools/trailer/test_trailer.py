"""Test scénáře traileru v2 (tools/trailer/reels/trailer.json), běží v pp-dev:

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tools/trailer/test_trailer.py

Kontroly (v2, návrh docs/plans/2026-12-31-trailer-v2-design.md):
- karty výhod (styl "perk"): sedm dominant (Žižkovský vysílač, Vítkov, Vyšehrad, Karlův most, Staroměstské náměstí, Pražský hrad, Ruzyně),
  sub == ZCODES[code].d(strength) (ZCODES se počítá v prohlížeči z js/37-zony.js), kick obsahuje jméno dominanty a název bonusu,
- je záběr s pouštním červem (akce "worm" s návnadou, kamera "worm"), záběr s obsazením zóny Ruzyně, Letecká základna, nálet bitevních letounů a přelet nad Hradem,
- součet dur je 70–80 s, žádný záběr kratší než 1,8 s (žádné střihy po 9 snímcích) ani delší než 4,6 s,
- dominanty dějství I mají titulek "landmark" (jméno a čtvrť),
- žádná akce nepřepisuje vlastníka zóny.
Navíc: unikátní id, scény existují, kamery a titulky leží uvnitř záběru, délky na celé půldoby (9 snímků), celoreelové titulky odpovídají záběrovým (s "span").
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ACT1 = ['hrad_katedrala', 'karluv_most', 'staromestske_namesti', 'tyn', 'vaclavske_namesti', 'svaty_vaclav']
PERKS = ['zizkov_vysilac', 'vitkov', 'vysehrad', 'karluv_most', 'staromestske_namesti', 'prazsky_hrad', 'ruzyne']
errs = []


def chk(ok, msg):
    if not ok:
        errs.append(msg)
        print('CHYBA:', msg)


def zcodes_browser(pairs):
    """ZCODES[code].n a .d(strength) z js/37-zony.js spočtené v Chromu (Playwright)."""
    from playwright.sync_api import sync_playwright
    src = open(os.path.join(ROOT, 'js', '37-zony.js'), encoding='utf-8').read()
    i = src.index('var ZCODES={')
    j = src.index('\n};', i) + 3
    fn = "(P)=>{" + src[i:j] + "\nconst o={};P.forEach(p=>{o[p[0]]=o[p[0]]||{};o[p[0]][p[1]]=[ZCODES[p[0]].n,ZCODES[p[0]].d(p[1])];});return o;}"
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get('CHROME') or None, args=os.environ.get('CHROME_ARGS', '').split() or None)
        pg = br.new_page()
        out = pg.evaluate(fn, pairs)
        br.close()
    return out


def total_dur(shots):
    return sum(s['dur'] for s in shots)


def main():
    cfg = json.load(open(os.path.join(HERE, 'reels', 'trailer.json'), encoding='utf-8'))
    zones = json.load(open(os.path.join(ROOT, 'data', 'strategy', 'landmarks_zones.json'), encoding='utf-8'))
    ZL = {L['id']: L for L in zones['landmarks']}
    shots, fps = cfg['shots'], cfg['fps']

    # --- stavba ---
    ids = [s['id'] for s in shots]
    chk(len(set(ids)) == len(ids), 'id záběrů nejsou unikátní')
    for s in shots:
        chk(s['scene'] in cfg['scenes'], '%s: neznámá scéna %s' % (s['id'], s['scene']))
        n = round(s['dur'] * fps)
        chk(n % 9 == 0 and abs(n / float(fps) - s['dur']) < 1e-3, '%s: dur %s není násobek 9 snímků' % (s['id'], s['dur']))
        chk(1.8 - 1e-6 <= s['dur'] <= 4.6 + 1e-6, '%s: délka %.2f s mimo 1,8–4,6 s (rychlý střih)' % (s['id'], s['dur']))
        ts = [k['t'] for k in s['cam'] if 't' in k]
        chk(ts == sorted(ts) and abs(ts[-1] - s['dur']) < 1e-3, '%s: kamera nekončí v čase dur (%s vs %s)' % (s['id'], ts[-1], s['dur']))
        for t in s.get('titles', []):
            chk(0 <= t['t0'] < t['t1'] <= s['dur'] + 1e-6, '%s: titulek %r mimo záběr (%s–%s, dur %s)' % (s['id'], t.get('text'), t['t0'], t['t1'], s['dur']))
            chk(t['style'] in ('landmark', 'bonus', 'perk', 'act', 'end', 'card'), '%s: neznámý styl %s' % (s['id'], t['style']))
    # celoreelové titulky = záběrové v absolutním čase (titulek s "span" se protahuje do dalšího záběru)
    acc, absT = 0.0, []
    for s in shots:
        for t in s.get('titles', []):
            absT.append((round(acc + t['t0'], 3), round(acc + t['t1'] + t.get('span', 0), 3), t['text']))
        acc += s['dur']
    chk(sorted(absT) == sorted((t['t0'], t['t1'], t['text']) for t in cfg['titles']), 'reelové titulky neodpovídají záběrovým')
    for t in cfg['titles']:
        chk(t['t1'] <= total_dur(shots) + 1e-6, 'titulek %r končí za koncem traileru' % t.get('text'))

    # --- délka ---
    total = sum(s['dur'] for s in shots)
    print('součet dur: %.2f s (%d snímků)' % (total, round(total * fps)))
    chk(70 <= total <= 80, 'součet dur %.2f s mimo 70–80 s' % total)

    # --- karty výhod ---
    perk = [(s, t) for s in shots for t in s.get('titles', []) if t['style'] == 'perk']
    pairs = sorted({(ZL[t['lm']]['bonus']['code'], ZL[t['lm']]['bonus']['strength']) for _, t in perk if t.get('lm') in ZL})
    zc = zcodes_browser([list(p) for p in pairs])
    for s, t in perk:
        chk(t.get('lm') in ZL, '%s: karta výhody se zónou %r, která není v landmarks_zones.json' % (s['id'], t.get('lm')))
        if t.get('lm') not in ZL:
            continue
        code, st = ZL[t['lm']]['bonus']['code'], ZL[t['lm']]['bonus']['strength']
        n, d = zc[code][str(st)]
        chk(t['sub'] == d, '%s: perk sub %r != ZCODES[%s].d(%s) %r' % (s['id'], t['sub'], code, st, d))
        chk(n in t['kick'] and t['kick'].split(' · ')[0].split()[0] in ZL[t['lm']]['name'], '%s: kick %r neobsahuje dominantu a bonus %r' % (s['id'], t['kick'], n))
        chk(bool(t['text'].strip()) and t.get('code') == code and t.get('strength') == st, '%s: text/code/strength karty nesedí' % s['id'])
        chk(s.get('zone') == t['lm'], '%s: karta výhody není na záběru s obsazením zóny %s' % (s['id'], t['lm']))
        print('  karta %-22s %-30s %s' % (t['lm'], t['kick'], t['text']))
    chk(sorted(t['lm'] for _, t in perk) == sorted(PERKS), 'karty výhod pro %s, čekáno %s' % (sorted(t['lm'] for _, t in perk), sorted(PERKS)))
    for s, t in perk:   # zóna přejde na hráče (until) a kruh zóny je zapnutý
        chk(s.get('until') and 'zonById' in s['until'] and 'Z.who===0' in s['until'], '%s: záběr karty nemá until na obsazení zóny' % s['id'])
        chk(any('ZON.mesh' in a.get('code', '') and 'get:()=>true' in a.get('code', '') for a in s.get('actions', [])), '%s: kruh zóny není zapnutý' % s['id'])
    # zónový záběr nepřepisuje vlastníka: žádná akce nesmí sahat na Z.own
    for s in shots:
        for a in s.get('actions', []):
            chk('.own=' not in a.get('code', '').replace(' ', ''), '%s: akce přepisuje .own' % s['id'])

    # --- pouštní červ ---
    worm = [s for s in shots if any(a.get('op') == 'worm' for a in s.get('actions', []))]
    chk(len(worm) >= 1 and all(a.get('bait') for s in worm for a in s['actions'] if a.get('op') == 'worm'), 'chybí záběr s vynořením červa a návnadou')
    chk(sum(1 for s in shots if s.get('rel') == 'worm') >= 2, 'méně než dva záběry s kamerou na červa')
    chk(any(s['act'] == 2 and s['env'].get('sand', 0) >= .9 for s in shots), 'chybí písečná bouře v dějství Hrozba')

    # --- Ruzyně ---
    allcode = lambda s: ' '.join(a.get('code', '') for a in s.get('actions', []))
    chk(any(s.get('zone') == 'ruzyne' and s['scene'] == 'bitva_ruz' for s in shots), 'chybí obsazení zóny Ruzyně ve výseku Letiště')
    chk(any("spawn('airbase'" in allcode(s) for s in shots), 'chybí Letecká základna')
    chk(any("c:'sr'" in allcode(s) and s['scene'] == 'bitva_ruz' for s in shots) and any("g.spawn('strike'" in allcode(s) for s in shots), 'chybí nálet bitevních letounů z Ruzyně')
    chk(any("c:'sr'" in allcode(s) and s['scene'] == 'bitva' and s.get('rel') == 'stageair' for s in shots), 'chybí přelet bitevního letounu nad Hradem')
    chk(any(s['scene'] == 'mapa' and any(t['style'] == 'landmark' and 'ruzyne' in t.get('lm', []) for t in s.get('titles', [])) for s in shots), 'chybí záběr letiště z výšky s titulkem')
    chk('bitva_ruz' in cfg['scenes'] and cfg['scenes']['bitva_ruz']['win'][:2] == [-10100, -14700], 'scéna bitva_ruz není výsek Ruzyně')
    # záběry závislé na předchozím (červ 2, účinky karet, nálet) jsou ve stejné scéně hned po svém předchůdci
    byid = {s['id']: i for i, s in enumerate(shots)}
    for a_, b_ in (('W1', 'W2'), ('K2a', 'K2b'), ('K3a', 'K3b'), ('K6a', 'K6b'), ('R2a', 'R2b'), ('R2b', 'R3')):
        chk(byid[b_] == byid[a_] + 1 and shots[byid[a_]]['scene'] == shots[byid[b_]]['scene'], '%s musí následovat hned po %s ve stejné scéně' % (b_, a_))

    # --- dominanty dějství I ---
    for lid in ACT1:
        got = [(s['id'], t) for s in shots if s.get('act') == 1 for t in s.get('titles', []) if t['style'] == 'landmark' and lid in t.get('lm', [])]
        chk(bool(got), 'dominanta %s nemá titulek landmark v dějství I' % lid)
        for sid, t in got:
            chk(bool(t['text'].strip()) and bool(t['sub'].strip()) and 'Praha' in t['sub'], '%s: titulek %s bez jména nebo čtvrti (%r / %r)' % (sid, lid, t['text'], t['sub']))

    print('CELKEM: %s (%d záběrů)' % ('OK' if not errs else 'SELHALO, %d chyb' % len(errs), len(shots)))
    sys.exit(1 if errs else 0)


if __name__ == '__main__':
    main()
