"""Lint herního kódu (ESLint) s baseline známých nálezů.

Spuštění v kontejneru:
    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/lint.py [--page beta/index.html] [--update-baseline]

Vytáhne inline <script> bloky ze stránky do .cache/lint/ tak, že čísla řádků sedí s HTML
(zbytek souboru nahradí prázdnými řádky), spustí ESLint (eslint.config.mjs) a porovná nálezy
s tests/lint_baseline.json. Selže jen na NOVÝCH nálezech, staré dluhy neblokují práci.
U bety zkontroluje i datové soubory misí beta/mise-*.js (klasické scripty, nálezy s předponou souboru)
a jádro hry beta/js/*.js: soubory v pořadí zavaděče (PPJS v beta/index.html) a háčky window.__ppHooks ze stránky se spojí
do jednoho scriptu (sdílený globální rozsah = kolize jmen napříč soubory, nedefinované proměnné, kolize s vlastnostmi window).
Nálezy v jádře mají jméno souboru a řádek v něm; klíč baseline je jako u stránky (bez předpony), takže přesun kódu mezi soubory baseline nemění.
Navíc hlídá: každý soubor beta/js je v PPJS a naopak, začíná 'use strict'; a končí window.__ppLoaded.push(jméno), ochranu v damage().
"""
import glob, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = sys.argv[sys.argv.index('--page') + 1] if '--page' in sys.argv else 'index.html'
OUTDIR = os.path.join(ROOT, '.cache', 'lint')
BASELINE = os.path.join(ROOT, 'tests', 'lint_baseline.json')


def extract(page):
    html = open(os.path.join(ROOT, page), encoding='utf-8').read()
    os.makedirs(OUTDIR, exist_ok=True)
    for f in os.listdir(OUTDIR):
        os.remove(os.path.join(OUTDIR, f))
    files = []
    for n, m in enumerate(re.finditer(r'<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>', html, flags=re.S)):
        attrs, body = m.group(1), m.group(2)
        if 'importmap' in attrs or 'application/json' in attrs:
            continue
        if 'window.__ppHooks=function(){' in body:   # háčky jádra bety: lintují se spolu s beta/js (sdílené globály)
            continue
        kind = 'module' if 'module' in attrs else 'script'
        before = html[:m.start(2)]
        line_pad = '\n' * before.count('\n')
        col_pad = ' ' * (len(before) - before.rfind('\n') - 1)
        name = os.path.join(OUTDIR, '%s.%d.%s.js' % (page.replace('/', '_'), n, kind))
        open(name, 'w', encoding='utf-8').write(line_pad + col_pad + body)
        files.append((name, page))
    # beta: jádro hry beta/js/*.js (klasické scripty ve sdíleném globálním rozsahu) spojené do jednoho souboru + háčky ze stránky
    if page.replace(os.sep, '/').startswith('beta/'):
        files.append(core(page, html))
    # beta: datové soubory misí (klasické scripty před modulem, window.PP_MIS)
    if page.replace(os.sep, '/').startswith('beta/'):
        for src in sorted(glob.glob(os.path.join(ROOT, os.path.dirname(page), 'mise-*.js'))):
            rel = os.path.relpath(src, ROOT).replace(os.sep, '/')
            name = os.path.join(OUTDIR, '%s.script.js' % rel.replace('/', '_'))
            shutil.copyfile(src, name)
            files.append((name, rel))
    return files


CORE = {}   # spojený soubor jádra -> [(zdrojový soubor, řádek)] pro každý řádek
PROBLEMS = []   # nálezy mimo ESLint (struktura jádra bety)


def core(page, html):
    """Spojí beta/js/*.js v pořadí PPJS a háčky window.__ppHooks ze stránky do jednoho klasického scriptu."""
    m = re.search(r"const PPJS=window\.PPJS=\[([^\]]*)\]", html)
    names = re.findall(r"'([\w-]+)'", m.group(1)) if m else []
    jsdir = os.path.join(os.path.dirname(page), 'js')
    ondisk = sorted(os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(ROOT, jsdir, '*.js')))
    if not names:
        PROBLEMS.append('%s: chybí seznam souborů jádra const PPJS=window.PPJS=[…]' % page)
    for n in sorted(set(ondisk) - set(names)):
        PROBLEMS.append('%s/%s.js: soubor jádra není v PPJS (zavaděč ho nenačte)' % (jsdir, n))
    for n in sorted(set(names) - set(ondisk)):
        PROBLEMS.append('%s: PPJS uvádí %s, soubor %s/%s.js neexistuje' % (page, n, jsdir, n))
    out, lmap = [], []
    for n in names:
        rel = '%s/%s.js' % (jsdir, n)
        if not os.path.exists(os.path.join(ROOT, rel)):
            continue
        src = open(os.path.join(ROOT, rel), encoding='utf-8').read().rstrip('\n').split('\n')
        if src[0] != "'use strict';":
            PROBLEMS.append("%s:1: soubor jádra musí začínat 'use strict';" % rel)
        if src[-1] != "window.__ppLoaded.push('%s');" % n:
            PROBLEMS.append("%s:%d: soubor jádra musí končit window.__ppLoaded.push('%s');" % (rel, len(src), n))
        for i, l in enumerate(src):
            out.append(l); lmap.append((rel, i + 1))
    hm = re.search(r'<script>\n((?://[^\n]*\n)*window\.__ppHooks=function\(\)\{.*?)</script>', html, flags=re.S)
    if hm:
        first = html[:hm.start(1)].count('\n') + 1
        for i, l in enumerate(hm.group(1).rstrip('\n').split('\n')):
            out.append(l); lmap.append((page, first + i))
    else:
        PROBLEMS.append('%s: chybí háčky window.__ppHooks=function(){…} (window.__dbg / window.__game pro testy)' % page)
    txt = '\n'.join(out)
    if names and 'if(!(amt>0))return;' not in txt.replace(' ', ''):
        PROBLEMS.append('%s: v damage() chybí ochrana if(!(amt>0))return;' % jsdir)
    name = os.path.join(OUTDIR, '%s.core.js' % jsdir.replace('/', '_'))
    open(name, 'w', encoding='utf-8').write(txt + '\n')
    CORE[os.path.realpath(name)] = lmap
    return name, page


def key(msg, page, src_path=None):
    # stabilní klíč nálezu: pravidlo + zpráva + text řádku (ne číslo řádku, to se posouvá); u jiného souboru než stránky předpona souboru
    # (jádro bety beta/js/*.js se počítá jako stránka: klíč bez předpony, přesun kódu mezi soubory jádra baseline nemění)
    src_path = src_path or page
    src = open(os.path.join(ROOT, src_path), encoding='utf-8').read().split('\n')
    line = src[msg['line'] - 1].strip() if 0 < msg.get('line', 0) <= len(src) else ''
    k = '%s | %s | %s' % (msg.get('ruleId'), msg.get('message'), line[:160])
    is_core = src_path.replace(os.sep, '/').startswith(os.path.dirname(page).replace(os.sep, '/') + '/js/') if os.path.dirname(page) else False
    return k if src_path == page or is_core else src_path + ': ' + k


def main():
    pairs = extract(PAGE)
    files = [f for f, _ in pairs]
    srcof = {os.path.realpath(f): s for f, s in pairs}
    eslint = os.path.join(ROOT, 'node_modules', '.bin', 'eslint')
    if not os.path.exists(eslint):
        subprocess.run(['npm', 'ci' if os.path.exists(os.path.join(ROOT, 'package-lock.json')) else 'install',
                        '--no-audit', '--no-fund', '--loglevel=error'], cwd=ROOT, check=True)
    r = subprocess.run([eslint, '--no-warn-ignored', '-f', 'json'] + files, cwd=ROOT, capture_output=True, text=True)
    try:
        res = json.loads(r.stdout)
    except ValueError:
        print(r.stdout[-2000:], r.stderr[-2000:]); print('LINT: SELHALO (ESLint nespustil)'); sys.exit(1)
    found = []
    for f in res:
        rp = os.path.realpath(f.get('filePath', ''))
        sp = srcof.get(rp, PAGE)
        for m in f['messages']:
            if rp in CORE:   # spojené jádro bety: zpět na soubor a řádek
                lm = CORE[rp]
                sp, m['line'] = lm[m['line'] - 1] if 0 < m.get('line', 0) <= len(lm) else (PAGE, 0)
            m['_src'] = sp
            found.append((m, key(m, PAGE, sp)))
    base = json.load(open(BASELINE, encoding='utf-8')) if os.path.exists(BASELINE) else {}
    known = set(base.get(PAGE, []))
    if '--update-baseline' in sys.argv:
        base[PAGE] = sorted({k for _, k in found})
        json.dump(base, open(BASELINE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('baseline %s: %d nálezů uloženo' % (PAGE, len(base[PAGE])))
        return
    for p in PROBLEMS:   # struktura jádra bety: vždy chyba, nejde do baseline
        print(p)
    new = [(m, k) for m, k in found if k not in known]
    fixed = known - {k for _, k in found}
    for m, k in new:
        print('%s:%d:%d  %s  %s' % (m.get('_src', PAGE), m.get('line', 0), m.get('column', 0), m.get('ruleId'), m.get('message')))
    ncore = sum(len({s for s, _ in lm if s != PAGE}) for lm in CORE.values())
    nmis = sum(1 for _, s in pairs if os.path.basename(s).startswith('mise-'))
    print('lint %s (+%d souborů misí%s): %d nálezů celkem, %d nových, %d známých opraveno' % (
        PAGE, nmis, ', jádro %d souborů' % ncore if CORE else '', len(found), len(new), len(fixed)))
    if fixed:
        print('  (opravené známé nálezy: spusť s --update-baseline, ať se baseline zmenší)')
    bad = new or PROBLEMS
    print('LINT:', 'OK' if not bad else 'SELHALO')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
