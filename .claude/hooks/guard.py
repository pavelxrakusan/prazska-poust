#!/usr/bin/env python3
"""Hlídač hranic projektu Pražská poušť (PreToolUse hook pro Claude Code).

Uvnitř projektu je povoleno všechno, mimo projekt nic. Hook dostane na stdin
JSON s voláním nástroje a při porušení skončí kódem 2 (Claude Code akci
zablokuje a důvod ukáže modelu). Při jakékoli chybě blokuje (fail closed).

Vrstvy ochrany (viz CLAUDE.md, Hranice projektu):
- sandbox (settings.json): Bash čte a zapisuje jen projekt, nesmí do .git/hooks,
  .git/config, .claude/ a bezpečnostních souborů;
- mimo sandbox běží jen pár přesných tvarů příkazů (excludedCommands):
  git push/fetch/pull na origin, gh auth status, gh api na tento repozitář,
  docker compose s docker/compose.yml a -p pp-dev, výpisy a pp-* cíle.
  Pro ně hlídač používá POVOLENÉ TVARY (allowlist), ne seznam zákazů;
- zamčené soubory (.claude/, docker/compose.yml, Dockerfile, test hlídače)
  mění jen Pavel: odemkne je `touch ~/.claude/pp-unlock` (platí 30 minut).
Test: python3 tests/test_guard.py
"""
import json, os, re, shlex, sys, time

PROJECT = os.path.realpath(os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
HOME = os.path.realpath(os.path.expanduser('~'))
SUPABASE_REF = 'ryfhbzotchnirkbtslzf'
GITHUB_REPO = 'pavelxrakusan/prazska-poust'
GITHUB_OWNER, GITHUB_NAME = GITHUB_REPO.split('/')
# paměť Claude Code pro tento projekt (jediná povolená složka mimo projekt, schválil Pavel)
MEMORY = os.path.join(HOME, '.claude', 'projects', PROJECT.replace(os.sep, '-'), 'memory')
TMPDIR = os.path.realpath(os.environ.get('TMPDIR') or '/tmp/claude')
TMP_PREFIXES = ('/tmp/claude', '/private/tmp/claude')   # sandbox Claude Code (claude-<uid>)
GIT_DIR = os.path.join(PROJECT, '.git')
UNLOCK = os.path.join(HOME, '.claude', 'pp-unlock')     # vytváří jen Pavel ve svém terminálu
UNLOCK_TTL = 30 * 60
# zamčené cesty (relativně ke kořeni): bezpečnostní nastavení a vše, co běží mimo sandbox
LOCKED = ('.claude', '.mcp.json', 'docker/compose.yml', 'docker/Dockerfile', 'tests/test_guard.py',
          '.gitmodules', '.gitattributes', '.git')
COMPOSE = 'docker/compose.yml'
COMPOSE_PROJECT = 'pp-dev'

MCP_ALLOWED = (
    'mcp__plugin_supabase_supabase__', 'mcp__plugin_github_github__',
    'mcp__claude-in-chrome__', 'mcp__plugin_chrome-devtools-mcp_chrome-devtools__',
    'mcp__plugin_claude-platform_docs__', 'mcp__claude_ai_Claude_Docs__', 'mcp__easel__',
)


def block(why):
    sys.stderr.write('BLOKOVÁNO hlídačem projektu: ' + why +
                     '\nPracuj jen uvnitř ' + PROJECT + ' (viz CLAUDE.md, sekce Hranice projektu). '
                     'Když to opravdu potřebuješ, zeptej se Pavla, hlídač neobcházej.\n')
    sys.exit(2)


def under(rp, base):
    return rp == base or rp.startswith(base + os.sep)


def real(p, cwd=None):
    p = os.path.expanduser(p.replace('${HOME}', HOME).replace('$HOME', HOME))
    if not os.path.isabs(p):
        p = os.path.join(cwd or PROJECT, p)
    return os.path.realpath(p)


def inside(p, cwd=None):
    if p is None or p == '':
        return True
    if not isinstance(p, str) or '\0' in p:
        return False
    rp = real(p, cwd)
    if under(rp, PROJECT) or under(rp, MEMORY) or under(rp, TMPDIR):
        return True
    return any(rp == t or rp.startswith(t + '-') or rp.startswith(t + os.sep) for t in TMP_PREFIXES)


def unlocked():
    try:
        return (time.time() - os.stat(UNLOCK).st_mtime) < UNLOCK_TTL
    except OSError:
        return False


def locked_path(p, cwd=None):
    """Je cesta zamčená (bezpečnostní soubor projektu nebo cokoli v .git/.claude, i vnořeném)?"""
    if not isinstance(p, str):
        return False
    rp = real(p, cwd)
    if not under(rp, PROJECT):
        return False
    rel = os.path.relpath(rp, PROJECT)
    parts = rel.split(os.sep)
    if any(x in ('.git', '.claude') or x.endswith('.git') for x in parts):
        return True
    return any(rel == l or rel.startswith(l + os.sep) for l in LOCKED)


# ---------- rozklad příkazu ----------

def strip_quoted(cmd):
    """Text bez obsahu heredoců a uvozovek (pro hledání klíčových slov bez falešných poplachů)."""
    s = re.sub(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(\n|$)", ' ', cmd, flags=re.S)
    s = re.sub(r"'[^']*'", "''", s)
    s = re.sub(r'"(\\.|[^"\\])*"', '""', s)
    return s


def simple_commands(cmd):
    """Rozdělí příkaz na jednoduché příkazy (seznamy tokenů) podle ; && || | ( ) a nových řádků."""
    body = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2\s*(\n|$)", r' \3\n', cmd, flags=re.S)
    body = re.sub(r'\\\n', ' ', body).replace('\n', ' ; ')
    try:
        lex = shlex.shlex(body, posix=True, punctuation_chars=';&|()<>')
        lex.whitespace_split = True
        lex.commenters = ''
        toks = list(lex)
    except ValueError:
        toks = strip_quoted(body).split()
    out, cur = [], []
    for t in toks:
        if t and set(t) <= set(';&|()'):
            if cur:
                out.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur:
        out.append(cur)
    return out


GUARDED = ('docker', 'docker-compose', 'git', 'gh', 'supabase')
WRAPPERS = ('env', 'command', 'exec', 'nohup', 'time', 'builtin', 'nice', 'timeout', 'xargs', 'sh', 'bash',
            'zsh', 'dash', 'ksh', 'fish', 'eval', 'source', '.', 'sudo', 'caffeinate', 'script', 'find',
            'parallel', 'watch', 'unbuffer', 'stdbuf', 'npx', 'bunx', 'pnpx', 'arch')


def program(tokens):
    """(program, argumenty). Před git/gh/docker nesmí být přiřazení proměnných ani obal."""
    if not tokens:
        return '', []
    first = tokens[0]
    if os.path.basename(first) in WRAPPERS and any(re.match(r'^\s*(\S*/)?(docker|git|gh|supabase)(\s|$)', t) for t in tokens[1:]):
        block('git/gh/docker/supabase nespouštěj přes ' + first + ', jen přímo na začátku příkazu')
    names = [os.path.basename(t) for t in tokens]
    hit = [i for i, n in enumerate(names) if n in GUARDED]
    if hit and hit[0] > 0:
        pre = tokens[:hit[0]]
        if any(re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', t) for t in pre) or os.path.basename(first) in WRAPPERS:
            block('git/gh/docker/supabase spouštěj přímo na začátku příkazu, bez proměnných prostředí a obalů (' + first + ')')
    return os.path.basename(first), tokens[1:]


def no_expansion(args, what, allow_braces_after=()):
    """Tokeny příkazů mimo sandbox nesmí obsahovat expanze shellu ($, `, ~, glob)."""
    prev = ''
    for t in args:
        if prev in allow_braces_after:
            if re.search(r'[$`]', t.replace('{{', '').replace('}}', '')) or '$(' in t:
                block(what + ': expanze shellu v argumentu není povolená (' + t + ')')
        elif re.search(r'[$`*?\[\]{}]', t) or t.startswith('~') or '/~' in t:
            block(what + ': expanze shellu nebo glob v argumentu není povolená (' + t + ')')
        prev = t


def is_pp(name):
    return isinstance(name, str) and name.startswith('pp-') and re.match(r'^[A-Za-z0-9_.:/-]+$', name) is not None


def split_opts(args, value_opts, stop_at_pos=False):
    """Rozdělí argumenty na (přepínače, poziční). Seskupené krátké přepínače rozbalí na písmena.
    stop_at_pos: po prvním pozičním argumentu (kontejner u exec/run) už jde o příkaz uvnitř kontejneru."""
    opts, pos, i = [], [], 0
    while i < len(args):
        t = args[i]
        if stop_at_pos and pos:
            pos.extend(args[i:]); break
        if t == '--':
            pos.extend(args[i + 1:]); break
        if t.startswith('--'):
            name, eq, val = t.partition('=')
            if name in value_opts and not eq:
                opts.append((name, args[i + 1] if i + 1 < len(args) else '')); i += 2; continue
            opts.append((name, val if eq else None)); i += 1; continue
        if t.startswith('-') and len(t) > 1:
            letters = t[1:]
            for j, ch in enumerate(letters):
                name = '-' + ch
                if name in value_opts:
                    rest = letters[j + 1:]
                    if rest:
                        opts.append((name, rest.lstrip('='))); i += 1
                    else:
                        opts.append((name, args[i + 1] if i + 1 < len(args) else '')); i += 2
                    break
                opts.append((name, None))
            else:
                i += 1
            continue
        pos.append(t); i += 1
    return opts, pos


# ---------- Docker (allowlist) ----------

def check_compose_file():
    """Obsah docker/compose.yml: jen bezpečné klíče (je zamčený, tohle je druhá pojistka)."""
    p = os.path.join(PROJECT, COMPOSE)
    try:
        txt = open(p, encoding='utf-8').read()
    except OSError:
        block('chybí ' + COMPOSE)
    bad = re.findall(r'^\s*(privileged|network_mode|pid|ipc|uts|userns_mode|cap_add|devices|device_cgroup_rules|'
                     r'security_opt|volumes_from|include|extends|cgroup_parent|runtime|sysctls|extra_hosts|'
                     r'external_links|links|secrets|configs)\s*:', txt, flags=re.M)
    for k in bad:
        if k == 'ipc' and re.search(r'^\s*ipc\s*:\s*["\']?private["\']?\s*$', txt, flags=re.M) and len(re.findall(r'^\s*ipc\s*:', txt, flags=re.M)) == 1:
            continue
        if k == 'security_opt' and re.search(r'security_opt:\s*\n\s*-\s*no-new-privileges:true\s*\n(?!\s*-)', txt):
            continue
        block(COMPOSE + ' obsahuje nepovolený klíč ' + k)
    if 'docker.sock' in txt:
        block(COMPOSE + ' připojuje docker.sock')
    for m in re.finditer(r'^\s*-\s*["\']?([^\s"\'#]+):(/[^\s"\'#:]*)', txt, flags=re.M):
        src = m.group(1)
        if src.startswith(('.', '/', '~', '$')):
            if not under(os.path.realpath(os.path.join(PROJECT, 'docker', src)), PROJECT):
                block(COMPOSE + ': připojení mimo projekt (' + src + ')')
        elif not re.match(r'^(127\.0\.0\.1:)?\d+$', src) and not is_pp(src):
            block(COMPOSE + ': svazek bez předpony pp- (' + src + ')')
    for m in re.finditer(r'^\s*-\s*["\']?([0-9.:]+):(\d+)["\']?\s*(#.*)?$', txt, flags=re.M):
        if not re.match(r'^127\.0\.0\.1:87\d\d$', m.group(1)):
            block(COMPOSE + ': port jen 127.0.0.1:8700–8799 (' + m.group(1) + ')')
    for m in re.finditer(r'^\s*(container_name|image|name)\s*:\s*["\']?([^\s"\'#]+)', txt, flags=re.M):
        if m.group(1) in ('container_name', 'name') and not is_pp(m.group(2)):
            block(COMPOSE + ': ' + m.group(1) + ' bez předpony pp- (' + m.group(2) + ')')


def host_safe(args, what):
    """Příkaz uvnitř kontejneru: glob a závorky neškodí, ale $… a `…` by shell provedl na Macu (mimo sandbox)."""
    for t in args:
        if '$' in t or '`' in t:
            block(what + ': $… a `…` by se vyhodnotily na Macu mimo sandbox (' + t + ')')


def check_compose(args):
    sub_i = next((i for i, a in enumerate(args) if a in ('exec', 'run')), None)
    if sub_i is not None:
        # přepínače compose a podpříkazu kontroluj přísně, příkaz uvnitř kontejneru jen na $ a `
        k = sub_i + 1
        while k < len(args) and args[k].startswith('-'):
            k += 2 if args[k] in ('-e', '--env', '-w', '--workdir', '--index') else 1
        no_expansion(args[:k + 1], 'docker compose')
        host_safe(args[k + 1:], 'docker compose ' + args[sub_i])
    else:
        no_expansion(args, 'docker compose')
    top = {'-f', '--file', '-p', '--project-name', '--profile', '--progress', '--ansi'}
    i, opts = 0, []
    while i < len(args) and args[i].startswith('-'):
        name, eq, val = args[i].partition('=')
        if name not in top:
            block('přepínač docker compose ' + name + ' není povolený')
        if eq:
            opts.append((name, val)); i += 1
        else:
            opts.append((name, args[i + 1] if i + 1 < len(args) else '')); i += 2
    files = [v for k, v in opts if k in ('-f', '--file')]
    names = [v for k, v in opts if k in ('-p', '--project-name')]
    if files != [COMPOSE] or names != [COMPOSE_PROJECT]:
        block('docker compose jen jako: docker compose -f ' + COMPOSE + ' -p ' + COMPOSE_PROJECT + ' …')
    check_compose_file()
    sub, rest = (args[i], args[i + 1:]) if i < len(args) else ('', [])
    allowed_simple = {'up', 'down', 'stop', 'start', 'restart', 'ps', 'logs', 'build', 'config', 'images',
                      'top', 'pull', 'ls', 'version', 'port', 'kill', 'rm', 'create', 'events', 'wait'}
    if sub in allowed_simple:
        opts2, pos = split_opts(rest, {'-t', '--timeout', '--tail', '-n', '--since', '--until', '--rmi',
                                       '--scale', '--wait-timeout', '--format', '--index', '--progress'})
        for k, v in opts2:
            if k == '--rmi' and v not in ('local',):
                block('docker compose down --rmi jen local')
            if k in ('-v', '--volumes') and sub not in ('down', 'rm'):
                block('přepínač ' + k + ' u compose ' + sub + ' není povolený')
        bad = [p for p in pos if p != 'pp-dev' and not re.match(r'^pp-[a-z0-9-]+$', p)]
        if bad:
            block('docker compose ' + sub + ': služby jen pp-… (' + ', '.join(bad) + ')')
        return
    if sub in ('exec', 'run'):
        ok_flags = {'-T', '-d', '--detach', '-i', '--interactive', '-t', '--tty', '--rm', '--no-deps', '-e', '--env',
                    '-w', '--workdir', '--index', '--no-TTY'}
        opts2, pos = split_opts(rest, {'-e', '--env', '-w', '--workdir', '--index'}, stop_at_pos=True)
        for k, v in opts2:
            if k not in ok_flags:
                block('přepínač ' + k + ' u docker compose ' + sub + ' není povolený (připojení, porty, uživatel, entrypoint…)')
            if k in ('-w', '--workdir') and not (v or '').startswith('/work'):
                block('workdir jen /work…')
        if not pos or not re.match(r'^pp-[a-z0-9-]+$', pos[0]):
            block('docker compose ' + sub + ' jen do služby pp-…')
        return
    block('docker compose ' + (sub or '(bez podpříkazu)') + ' není povolený')


def check_docker(args):
    if not args:
        return
    sub, rest = args[0], args[1:]
    if sub == 'compose':
        return check_compose(rest)
    if sub in ('version', '--version', '-v'):
        if rest and rest not in (['--format', '{{.Server.Version}}'],):
            no_expansion(rest, 'docker version', ('--format', '-f'))
        return
    if sub in ('ps', 'images'):
        no_expansion(rest, 'docker ' + sub, ('--format', '--filter', '-f'))
        for k, v in split_opts(rest, {'--format', '--filter', '-f', '-n', '--last'})[0]:
            if k not in ('-a', '--all', '-q', '--quiet', '--format', '--filter', '-f', '--no-trunc', '-s', '--size',
                         '-n', '--last', '-l', '--latest', '--digests'):
                block('přepínač ' + k + ' u docker ' + sub + ' není povolený')
        return
    if sub in ('logs', 'inspect', 'port', 'exec', 'rm', 'rmi', 'stop', 'start', 'restart'):
        if sub == 'exec':
            k = 0
            while k < len(rest) and rest[k].startswith('-'):
                k += 2 if rest[k] in ('-e', '--env', '-w', '--workdir') else 1
            no_expansion(rest[:k + 1], 'docker exec')
            host_safe(rest[k + 1:], 'docker exec')
        else:
            no_expansion(rest, 'docker ' + sub, ('--format', '-f') if sub == 'inspect' else ())
        vals = {'logs': {'--since', '--until', '-n', '--tail'}, 'inspect': {'-f', '--format', '--type'},
                'exec': {'-e', '--env', '-w', '--workdir'}, 'stop': {'-t', '--time'}, 'restart': {'-t', '--time'}}.get(sub, set())
        okf = {'logs': {'-f', '--follow', '-t', '--timestamps', '--details', '--since', '--until', '-n', '--tail'},
               'inspect': {'-f', '--format', '--type', '-s', '--size'},
               'exec': {'-i', '-t', '-d', '-T', '-e', '--env', '-w', '--workdir', '--interactive', '--tty', '--detach'},
               'rm': {'-f', '--force', '-v', '--volumes'}, 'rmi': {'-f', '--force'},
               'stop': {'-t', '--time'}, 'restart': {'-t', '--time'}, 'start': set(), 'port': set()}[sub]
        opts, pos = split_opts(rest, vals, stop_at_pos=(sub == 'exec'))
        for k, v in opts:
            if k not in okf:
                block('přepínač ' + k + ' u docker ' + sub + ' není povolený')
            if k in ('-w', '--workdir') and not (v or '').startswith('/work'):
                block('workdir jen /work…')
        targets = pos[:1] if sub in ('logs', 'port', 'exec') else pos
        if not targets:
            block('docker ' + sub + ' bez cíle: uveď prostředek pp-…')
        bad = [p for p in targets if not is_pp(p)]
        if bad:
            block('docker smí sahat jen na prostředky s předponou pp- (cíl: ' + ', '.join(bad) + ')')
        return
    block('docker ' + sub + ' není povolený. Kontejnery a obrazy spravuj přes '
          'docker compose -f ' + COMPOSE + ' -p ' + COMPOSE_PROJECT + ' (nové služby přidá Pavel do compose.yml)')


# ---------- git, gh, supabase ----------

GIT_OK = {'status', 'diff', 'log', 'show', 'add', 'rm', 'mv', 'commit', 'restore', 'reset', 'checkout', 'switch',
          'branch', 'stash', 'tag', 'merge', 'rev-parse', 'ls-files', 'blame', 'shortlog', 'describe', 'push',
          'fetch', 'pull', 'remote', 'config', 'grep', 'cherry-pick', 'revert', 'clean', 'rev-list', 'cat-file',
          'ls-tree', 'show-ref', 'reflog', 'version', 'help', 'check-ignore', 'diff-tree', 'count-objects',
          'merge-base', 'name-rev', 'for-each-ref', 'whatchanged', 'archive', 'gc', 'fsck'}
GIT_BAD_OPTS = ('--exec', '-x', '--extcmd', '--upload-pack', '--receive-pack', '--template', '--separate-git-dir',
                '--output', '--no-index', '--ext-diff', '--open-files-in-pager', '-O', '--git-dir', '--work-tree',
                '--config-env', '--exec-path', '--namespace', '--super-prefix', '--remote', '--repo')


def check_git(args, cwd):
    no_expansion([a for a in args if not a.startswith(('-m', '--message', '--format', '--pretty'))], 'git',
                 ('-m', '--message', '--format', '--pretty', '-S', '-G', '--grep', '--author', '-e'))
    i = 0
    while i < len(args) and args[i].startswith('-'):
        t = args[i]
        if t == '-C':
            if i + 1 >= len(args) or not inside(args[i + 1], cwd) or locked_path(args[i + 1], cwd) and args[i + 1] not in ('.', PROJECT):
                block('git -C jen kořen projektu')
            i += 2; continue
        if t in ('--no-pager', '-P', '--no-optional-locks', '--version', '--help', '--literal-pathspecs'):
            i += 1; continue
        block('globální přepínač gitu ' + t + ' není povolený (-c, --git-dir, --work-tree… mění konfiguraci nebo cíl)')
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1:]
    if sub not in GIT_OK:
        block('git ' + sub + ' není povolený (rebase -x, bisect run, submodule, filter-branch, credential, init, clone… '
              'by mohly spustit kód nebo sáhnout mimo projekt)')
    for a in rest:
        name = a.split('=', 1)[0]
        if name in GIT_BAD_OPTS or (sub == 'grep' and a.startswith('-O')):
            block('přepínač gitu ' + name + ' není povolený')
    if sub in ('push', 'fetch', 'pull'):
        opts, pos = split_opts(rest, {'-o', '--push-option', '--depth', '-j', '--jobs'})
        for k, v in opts:
            if k.startswith('--force') or k in ('-f', '-d', '--delete', '--mirror', '--prune', '--all', '--tags',
                                                '--no-verify', '--set-upstream', '-u', '--prune-tags', '--follow-tags'):
                if not (sub != 'push' and k in ('--tags', '--prune', '--all', '-u')):
                    block('git ' + sub + ' ' + k + ' není povolené')
        if pos and pos[0] != 'origin':
            block(sub + ' jen z/na origin (' + GITHUB_REPO + ')')
        for r in pos[1:]:
            if r.startswith(('+', ':')) or r.endswith(':') or '://' in r:
                block('refspec ' + r + ' (force, mazání nebo URL) není povolený')
    elif sub == 'remote':
        if not (rest == [] or rest == ['-v'] or rest == ['--verbose'] or (rest[:1] == ['get-url'] and rest[1:] == ['origin'])
                or (rest[:1] == ['show'] and rest[1:] in ([], ['origin']))):
            block('git remote jen čtení (git remote -v, get-url origin)')
    elif sub == 'config':
        opts, pos = split_opts(rest, {'--type', '--default'})
        names = {k for k, _ in opts}
        read_flags = {'--get', '--get-all', '--get-regexp', '--list', '-l', '--show-origin', '--show-scope',
                      '--local', '--type', '--default', '--null', '-z', '--name-only'}
        if names - read_flags or len(pos) > 1 or (pos and pos[0] in ('set', 'unset', 'edit', 'rename-section', 'remove-section')):
            block('git config jen čtení (zápis by šel zneužít ke spuštění kódu mimo sandbox)')
    elif sub == 'archive':
        for a in rest:
            if a.startswith('-o') or a.startswith('--output'):
                block('git archive --output není povolený')


def check_gh(args):
    no_expansion([a for a in args], 'gh', ('-b', '--body', '-t', '--title', '-q', '--jq', '--search', '-S'))
    opts, pos = split_opts(args, {'-R', '--repo', '-X', '--method', '-H', '--header', '-f', '-F', '--field',
                                  '--raw-field', '-q', '--jq', '-t', '--title', '-b', '--body', '--hostname',
                                  '--input', '-L', '--limit', '-s', '--state', '-l', '--label', '-B', '--base',
                                  '--head', '-a', '--assignee', '--json', '--search', '-S', '--template', '-w', '--web'})
    for k, v in opts:
        if k in ('-R', '--repo') and v != GITHUB_REPO:
            block('gh jen pro ' + GITHUB_REPO)
        if k in ('--hostname', '--input', '-H', '--header', '--template', '-F', '--body-file'):
            block('gh přepínač ' + k + ' není povolený')
        if k in ('--show-token', '-t') and pos[:1] == ['auth']:
            block('gh auth --show-token není povolené')
    for p in pos:
        if 'github.com' in p and GITHUB_REPO not in p:
            block('gh jen pro ' + GITHUB_REPO + ' (' + p + ')')
        if re.match(r'^[\w.-]+/[\w.-]+$', p) and p != GITHUB_REPO and not pos[0] == 'api':
            block('gh jen pro ' + GITHUB_REPO + ' (' + p + ')')
    if not pos:
        return
    ok = {('auth', 'status'), ('pr', 'list'), ('pr', 'view'), ('pr', 'create'), ('pr', 'status'), ('pr', 'checks'),
          ('pr', 'diff'), ('pr', 'comment'), ('issue', 'list'), ('issue', 'view'), ('issue', 'create'),
          ('issue', 'comment'), ('run', 'list'), ('run', 'view'), ('run', 'watch'), ('workflow', 'list'),
          ('workflow', 'view'), ('repo', 'view'), ('release', 'list'), ('release', 'view'), ('browse', None)}
    key = (pos[0], pos[1] if len(pos) > 1 else None)
    if pos[0] == 'auth' and (len(pos) != 2 or pos[1] != 'status' or opts):
        block('gh auth jen „gh auth status“ bez přepínačů')
    if pos[0] == 'api':
        method = next((v for k, v in opts if k in ('-X', '--method')), 'GET')
        if method.upper() != 'GET' or any(k in ('-f', '--field', '--raw-field') for k, _ in opts):
            block('gh api jen čtení (GET)')
        ep = pos[1] if len(pos) > 1 else ''
        if not ep.startswith('repos/' + GITHUB_REPO + '/') or '..' in ep or len(pos) > 2:
            block('gh api jen repos/' + GITHUB_REPO + '/…')
        return
    if key not in ok and (pos[0], None) not in ok:
        block('gh ' + ' '.join(pos[:2]) + ' není povolené (povolené: pr/issue list/view/create/comment, run/workflow list/view, auth status, api GET)')


def check_supabase(args):
    opts, pos = split_opts(args, {'--project-ref', '--workdir', '--db-url', '-o', '--output', '--org-id', '-p', '--password'})
    refs = [v for k, v in opts if k == '--project-ref']
    if refs != [SUPABASE_REF] and pos[:1] not in (['--version'], ['help'], ['migration'], ['gen']):
        block('supabase CLI vždy s --project-ref ' + SUPABASE_REF)
    for k, v in opts:
        if k in ('--db-url', '--org-id'):
            block('supabase ' + k + ' není povolený')
        if k == '--workdir' and not inside(v):
            block('supabase --workdir mimo projekt')
    if pos and pos[0] in ('projects', 'orgs', 'branches', 'sso', 'domains', 'vanity-subdomains', 'login', 'logout', 'secrets', 'link'):
        block('supabase ' + ' '.join(pos[:2]) + ' (správa účtu/projektů) není povolené')


# ---------- Bash ----------

PATH_RE = re.compile(r'(?:(?<=[\s"\'=:(<>])|^)((?:~|\$HOME|\$\{HOME\}|/Users|/Volumes|/home|/root|/etc|/private|/var|'
                     r'/System|/Library|/Applications|/opt|/usr/local|/tmp)(?:[^\s"\';|&):<>,]*))')


def check_bash(cmd, cwd):
    c = ' ' + cmd + ' '
    plain = ' ' + strip_quoted(cmd) + ' '
    # 1) cesty mimo projekt (i v uvozovkách: radši falešný poplach než únik). Hlavní ochrana je sandbox.
    for m in PATH_RE.finditer(c):
        raw = m.group(1)
        if raw.startswith(('/usr/local/bin', '/opt/homebrew/bin', '/opt/homebrew/opt')) or raw in ('/dev/null', '/tmp'):
            continue
        if not inside(raw, cwd):
            block('příkaz sahá mimo projekt: ' + raw)
    for tok in re.split(r'[\s"\';|&()<>=,]+', cmd):
        for part in tok.split(':'):
            if '..' in part.split('/') and not inside(part, cwd):
                block('relativní cesta vede mimo projekt: ' + part)
    if re.search(r'(^|[;&|(]\s*)cd\s*($|[;&|)])', plain.strip()) or re.search(r'(^|[;&|]\s*)cd\s+-\s*($|[;&|])', plain.strip()):
        block('holé cd (domovská složka) nebo cd - není povolené, používej cesty od kořene projektu')
    if re.search(r'\.git/(hooks|config|info)\b|core\.hooksPath|core\.fsmonitor|core\.pager|core\.sshCommand|GIT_CONFIG|GIT_SSH|GIT_EXEC|DOCKER_HOST|DOCKER_CONTEXT|DOCKER_CONFIG|GH_TOKEN|GH_REPO|GITHUB_TOKEN', c):
        block('git hooks/config, proměnné GIT_*/DOCKER_*/GH_* by mohly spustit kód nebo změnit cíl mimo sandbox')
    # 2) systém a globální instalace (bez obsahu uvozovek a heredoců)
    if re.search(r'(^|[\s;&|(])(sudo|su|doas)\s', plain):
        block('sudo/su není povoleno')
    if re.search(r'(^|[\s;&|(])brew\s+(install|reinstall|uninstall|upgrade|remove|rm|link|unlink|services|cleanup|tap|untap|autoremove)', plain):
        block('změny v Homebrew mění celý systém')
    if re.search(r'\bnpm\s+(i|install|add|uninstall|rm|remove|link|update)\b[^;&|]*(\s-g\b|--global)', plain) or re.search(r'\b(pnpm|yarn)\s+(global|add\s+-g)', plain):
        block('globální instalace npm balíčků')
    if re.search(r'\bpip3?\s+install\b', plain) and not re.search(r'(\.venv/bin/pip|--target|\s-t\s)', plain):
        block('pip install jen do virtuálního prostředí projektu: .venv/bin/pip install …')
    if re.search(r'\b(pkill|killall)\b', plain):
        block('pkill/killall může ukončit cizí procesy; ukončuj jen procesy podle PID, které jsi sám spustil')
    if re.search(r'\blaunchctl\b|\bcrontab\b|\bdefaults\s+(write|delete)\b|\bosascript\b|\bsystemsetup\b|\bnetworksetup\b|\bdscl\b|\bcsrutil\b|\bspctl\b|\bchflags\b', plain):
        block('změny systému / plánovačů / jiných aplikací')
    # 3) programy, které mohou běžet mimo sandbox: povolené tvary
    for tokens in simple_commands(cmd):
        prog, args = program(tokens)
        if prog == 'docker':
            check_docker(args)
        elif prog == 'docker-compose':
            block('používej docker compose -f ' + COMPOSE + ' -p ' + COMPOSE_PROJECT)
        elif prog == 'git':
            check_git(args, cwd)
        elif prog == 'gh':
            check_gh(args)
        elif prog == 'supabase':
            check_supabase(args)


# ---------- MCP ----------

def check_mcp(name, inp):
    if not name.startswith(MCP_ALLOWED):
        block('MCP nástroj ' + name + ' nepatří k projektu (povolené: Supabase hry, GitHub repozitář, prohlížeč pro test, dokumentace)')
    tool = name.split('__')[-1]
    if name.startswith('mcp__plugin_supabase_supabase__'):
        if re.search(r'create_project|delete|pause_project|restore_project|branch|organization|cost', tool):
            block('Supabase: správa projektů, větví ani mazání není povolené')
        pid = inp.get('project_id') or inp.get('projectId') or inp.get('ref')
        if tool not in ('authenticate', 'complete_authentication', 'search_docs') and pid != SUPABASE_REF:
            block('Supabase jen projekt hry (' + SUPABASE_REF + '), ne ' + str(pid))
    if name.startswith('mcp__plugin_github_github__'):
        if tool in ('create_repository', 'fork_repository', 'delete_repository', 'merge_pull_request', 'update_pull_request_branch'):
            block('GitHub: ' + tool + ' není povolené')
        owner, repo = inp.get('owner'), inp.get('repo')
        read_only = tool.startswith(('get_', 'list_', 'search_')) or tool in ('issue_read', 'pull_request_read')
        if (owner is not None or repo is not None) and (owner, repo) != (GITHUB_OWNER, GITHUB_NAME):
            if not (read_only and tool.startswith('search_')):
                block('GitHub jen ' + GITHUB_REPO)
        if not read_only and (owner, repo) != (GITHUB_OWNER, GITHUB_NAME):
            block('GitHub: zápis jen do ' + GITHUB_REPO)
    for k, v in inp.items():
        if isinstance(v, str) and v.strip().lower().startswith('file:'):
            block('MCP: file:// adresy nejsou povolené')
    for k in ('path', 'file_path', 'filePath', 'directory', 'dir', 'filename', 'outputPath', 'output_path', 'paths'):
        v = inp.get(k)
        for p in (v if isinstance(v, list) else [v]):
            if isinstance(p, str) and p and not inside(p):
                block('MCP nástroj sahá mimo projekt: ' + p)


def main():
    raw = sys.stdin.read()
    try:
        d = json.loads(raw)
    except Exception:
        block('nečitelný vstup hooku')
    tool = d.get('tool_name') or ''
    inp = d.get('tool_input') or {}
    cwd = d.get('cwd') or PROJECT
    if not inside(cwd):
        block('pracovní složka je mimo projekt: ' + cwd)
    if tool == 'Bash':
        check_bash(inp.get('command') or '', cwd)
    elif tool in ('Read', 'Edit', 'MultiEdit', 'Write', 'NotebookEdit', 'NotebookRead'):
        p = inp.get('file_path') or inp.get('notebook_path') or inp.get('path')
        if not inside(p, cwd):
            block(tool + ' mimo projekt: ' + str(p))
        if tool not in ('Read', 'NotebookRead') and locked_path(p, cwd) and not unlocked():
            block(tool + ' do zamčeného souboru ' + str(p) + ' (bezpečnostní nastavení, .git). '
                  'Změnu navrhni Pavlovi; odemkne ji příkazem `touch ~/.claude/pp-unlock` ve svém terminálu (30 min).')
    elif tool in ('Glob', 'Grep', 'LS'):
        for k in ('path', 'glob') + (('pattern',) if tool != 'Grep' else ()):
            p = inp.get(k)
            if not isinstance(p, str) or not p:
                continue
            base = re.split(r'[*?\[{]', p)[0] or '.'
            if not inside(base, cwd):
                block(tool + ' mimo projekt: ' + p)
    elif tool.startswith('mcp__'):
        check_mcp(tool, inp)
    sys.exit(0)


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # fail closed
        block('hlídač selhal (' + type(e).__name__ + ': ' + str(e)[:200] + '), akce zablokována')
