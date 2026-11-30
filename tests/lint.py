"""Lint herního kódu (ESLint) s baseline známých nálezů.

Spuštění v kontejneru:
    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/lint.py [--page beta/index.html] [--update-baseline]

Vytáhne inline <script> bloky ze stránky do .cache/lint/ tak, že čísla řádků sedí s HTML
(zbytek souboru nahradí prázdnými řádky), spustí ESLint (eslint.config.mjs) a porovná nálezy
s tests/lint_baseline.json. Selže jen na NOVÝCH nálezech, staré dluhy neblokují práci.
"""
import json, os, re, subprocess, sys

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
        kind = 'module' if 'module' in attrs else 'script'
        before = html[:m.start(2)]
        line_pad = '\n' * before.count('\n')
        col_pad = ' ' * (len(before) - before.rfind('\n') - 1)
        name = os.path.join(OUTDIR, '%s.%d.%s.js' % (page.replace('/', '_'), n, kind))
        open(name, 'w', encoding='utf-8').write(line_pad + col_pad + body)
        files.append(name)
    return files


def key(msg, page):
    # stabilní klíč nálezu: pravidlo + zpráva + text řádku (ne číslo řádku, to se posouvá)
    src = open(os.path.join(ROOT, page), encoding='utf-8').read().split('\n')
    line = src[msg['line'] - 1].strip() if 0 < msg.get('line', 0) <= len(src) else ''
    return '%s | %s | %s' % (msg.get('ruleId'), msg.get('message'), line[:160])


def main():
    files = extract(PAGE)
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
        for m in f['messages']:
            found.append((m, key(m, PAGE)))
    base = json.load(open(BASELINE, encoding='utf-8')) if os.path.exists(BASELINE) else {}
    known = set(base.get(PAGE, []))
    if '--update-baseline' in sys.argv:
        base[PAGE] = sorted({k for _, k in found})
        json.dump(base, open(BASELINE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('baseline %s: %d nálezů uloženo' % (PAGE, len(base[PAGE])))
        return
    new = [(m, k) for m, k in found if k not in known]
    fixed = known - {k for _, k in found}
    for m, k in new:
        print('%s:%d:%d  %s  %s' % (PAGE, m.get('line', 0), m.get('column', 0), m.get('ruleId'), m.get('message')))
    print('lint %s: %d nálezů celkem, %d nových, %d známých opraveno' % (PAGE, len(found), len(new), len(fixed)))
    if fixed:
        print('  (opravené známé nálezy: spusť s --update-baseline, ať se baseline zmenší)')
    print('LINT:', 'OK' if not new else 'SELHALO')
    sys.exit(1 if new else 0)


if __name__ == '__main__':
    main()
