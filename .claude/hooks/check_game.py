#!/usr/bin/env python3
"""Rychlá kontrola herního HTML po každé úpravě (PostToolUse hook, < 1 s).

Hlídá pasti z CLAUDE.md hned po editu, dřív než se spustí ESLint v Dockeru:
- lokální proměnná nebo parametr `H` (zastiňuje globální výšku terénu H(x,z)),
- nové duplicitní deklarace na nejvyšší úrovni hlavního scriptu (kolize jmen = nesmrtelné jednotky),
- odstraněné háčky window.__dbg / window.__game a ochrana v damage().
Při problému skončí kódem 2: Claude Code ukáže zprávu modelu (úprava už proběhla, má ji opravit).
Ruční spuštění: python3 .claude/hooks/check_game.py index.html
"""
import json, os, re, sys

KNOWN_DUPES = {'POPCAP', 'UPV', 'makeField', 'FACN'}


def check(path):
    s = open(path, encoding='utf-8').read()
    problems = []
    for m in re.finditer(r'\b(?:var|let|const)\s+H\s*[=;,]|function\s*\w*\s*\(([^)]*)\)', s):
        if m.group(0).startswith(('var', 'let', 'const')):
            problems.append('řádek %d: lokální proměnná H (globální H(x,z) je výška terénu)' % (s.count('\n', 0, m.start()) + 1))
        elif m.group(1) and re.search(r'(^|,)\s*H\s*(,|$|=)', m.group(1)):
            problems.append('řádek %d: parametr H (globální H(x,z) je výška terénu)' % (s.count('\n', 0, m.start()) + 1))
    # deklarace na nejvyšší úrovni: hlavní script je IIFE bez odsazení, deklarace začínají na začátku řádku
    names = {}
    for m in re.finditer(r'^(?:function\s+([A-Za-z_$][\w$]*)\s*\(|(?:var|let|const)\s+([A-Za-z_$][\w$]*)\s*=)', s, flags=re.M):
        n = m.group(1) or m.group(2)
        names.setdefault(n, []).append(s.count('\n', 0, m.start()) + 1)
    for n, lines in names.items():
        if len(lines) > 1 and n not in KNOWN_DUPES:
            problems.append('duplicitní deklarace %s na řádcích %s (kolize jmen)' % (n, ', '.join(map(str, lines[:4]))))
    if 'window.__dbg=' not in s or '__game' not in s:
        problems.append('chybí háčky window.__dbg / window.__game (používají je testy)')
    if 'function damage' in s and 'if(!(amt>0))return;' not in s.replace(' ', ''):
        problems.append('v damage() chybí ochrana if(!(amt>0))return;')
    return problems


def main():
    try:
        d = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    p = (d.get('tool_input') or {}).get('file_path') or ''
    if not p.endswith('.html') or os.path.basename(p).startswith('_test'):
        sys.exit(0)
    if not os.path.exists(p):
        sys.exit(0)
    problems = check(p)
    if problems:
        sys.stderr.write('Kontrola ' + os.path.basename(p) + ' (pasti z CLAUDE.md):\n- ' + '\n- '.join(problems[:12]) + '\n')
        sys.exit(2)
    sys.exit(0)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        pr = check(sys.argv[1]); print('\n'.join(pr) or 'OK'); sys.exit(1 if pr else 0)
    main()
