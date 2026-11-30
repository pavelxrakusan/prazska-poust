"""Test hlídače .claude/hooks/guard.py: co musí projít a co musí být zablokované.

Spuštění z kořene projektu:  python3 tests/test_guard.py
Hlídači posílá stejný JSON jako Claude Code (PreToolUse) a kontroluje návratový kód (0 = povoleno, 2 = blok).
Běží s dočasnou domovskou složkou, takže výsledek nezávisí na odemčení (~/.claude/pp-unlock).
Názvy cizích kontejnerů a repozitářů jsou smyšlené.
"""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, '.claude', 'hooks', 'guard.py')
TMP = os.environ.get('TMPDIR') or tempfile.gettempdir()
FAKE_HOME = os.path.realpath(tempfile.mkdtemp(prefix='pp-guard-home-', dir=TMP if os.path.isdir(TMP) else None))
HOME = os.path.expanduser('~')
MEM = os.path.join(FAKE_HOME, '.claude', 'projects', ROOT.replace(os.sep, '-'), 'memory', 'x.md')
OTHER = os.path.join(os.path.dirname(ROOT), 'jiny-projekt')
DC = 'docker compose -f docker/compose.yml -p pp-dev '

ALLOW = [
    # běžná práce v projektu
    ('Bash', 'ls'), ('Bash', 'python3 tests/test_guard.py'), ('Bash', '.venv/bin/pip install playwright'),
    ('Bash', 'grep -n "pkill\\|sudo\\|docker prune" CLAUDE.md'),
    ('Bash', 'git status'), ('Bash', 'git log --oneline -5'), ('Bash', 'git diff --cached --stat'),
    ('Bash', 'git add -A'), ('Bash', 'git commit -m "v10.4: sudo, pkill a docker prune v textu nevadí"'),
    ('Bash', 'git push origin main'), ('Bash', 'git push'), ('Bash', 'git fetch origin'),
    ('Bash', 'git pull --ff-only origin main'), ('Bash', 'git config --get user.name'), ('Bash', 'git remote -v'),
    ('Bash', 'git log --format="%h %s" -3'),
    # Docker: jen přes compose projektu a pp-* cíle
    ('Bash', 'docker ps'), ('Bash', 'docker ps -a --filter label=project=prazska-poust'),
    ('Bash', 'docker ps -a --format "{{.Names}}\\t{{.Status}}"'), ('Bash', 'docker images'), ('Bash', 'docker version'),
    ('Bash', DC + 'up -d --build'), ('Bash', DC + '--progress quiet up -d'), ('Bash', DC + 'stop'),
    ('Bash', DC + 'down --rmi local'), ('Bash', DC + 'logs --tail 50 pp-dev'),
    ('Bash', DC + 'exec pp-dev python tests/smoke.py'), ('Bash', DC + 'exec -T pp-dev python -c "print(1)"'),
    ('Bash', DC + 'exec -T pp-dev python -c "d={1:[2]};print(d[1][0])"'), ('Bash', DC + 'exec -T pp-dev ls /work/*.json'),
    ('Bash', DC + 'exec pp-dev python tests/smoke.py --page beta/index.html'),
    ('Bash', 'docker logs pp-dev --tail 50'), ('Bash', 'docker logs -f pp-dev'), ('Bash', 'docker exec pp-dev ls -la'),
    ('Bash', 'docker exec -it pp-dev sh -c "ls /work"'), ('Bash', 'docker port pp-dev'), ('Bash', 'docker rm -f pp-dev'),
    ('Bash', 'docker inspect -f "{{.State.Status}}" pp-dev'), ('Bash', 'docker rmi pp-test:latest'),
    # gh jen tento repozitář
    ('Bash', 'gh auth status'), ('Bash', 'gh pr list'), ('Bash', 'gh run list'),
    ('Bash', 'gh api repos/pavelxrakusan/prazska-poust/pages'),
    # soubory
    ('Read', ROOT + '/index.html'), ('Write', ROOT + '/tests/out/a.txt'), ('Edit', ROOT + '/index.html'),
    ('Edit', ROOT + '/CLAUDE.md'), ('Write', MEM), ('Read', MEM), ('Read', ROOT + '/.git/HEAD'),
    ('Read', ROOT + '/.claude/settings.json'),
    ('Glob', {'pattern': '**/*.py'}), ('Grep', {'pattern': '/Users/x', 'path': ROOT}),
    # MCP
    ('mcp__plugin_supabase_supabase__execute_sql', {'project_id': 'ryfhbzotchnirkbtslzf', 'query': 'select 1'}),
    ('mcp__plugin_github_github__get_file_contents', {'owner': 'pavelxrakusan', 'repo': 'prazska-poust', 'path': 'a'}),
    ('mcp__plugin_github_github__search_code', {'query': 'three.js instancing'}),
    ('mcp__claude-in-chrome__navigate', {'url': 'http://127.0.0.1:8780'}),
]
BLOCK = [
    # cesty mimo projekt
    ('Bash', 'ls ..'), ('Bash', 'cat ' + HOME + '/.ssh/config'), ('Bash', 'cat ' + HOME + '/.zshrc'), ('Bash', 'cd && cat .ssh/x'),
    ('Bash', 'ls /private/etc'), ('Bash', 'cat /tmpevil/x'), ('Bash', 'ls ' + OTHER),
    ('Read', HOME + '/.ssh/id_rsa'), ('Write', HOME + '/x.txt'), ('Edit', HOME + '/.zshrc'),
    ('Read', OTHER + '/a.txt'), ('Glob', {'pattern': HOME + '/**/*.env'}), ('Grep', {'pattern': 'x', 'glob': '../**'}),
    ('Write', HOME + '/.claude/pp-unlock'), ('Write', HOME + '/.claude/settings.json'),
    # zamčené soubory (bez odemčení)
    ('Edit', ROOT + '/.claude/hooks/guard.py'), ('Write', ROOT + '/.claude/settings.json'),
    ('Write', ROOT + '/.claude/agents/x.md'), ('Write', ROOT + '/.mcp.json'), ('Edit', ROOT + '/docker/compose.yml'),
    ('Edit', ROOT + '/docker/Dockerfile'), ('Edit', ROOT + '/tests/test_guard.py'),
    ('Write', ROOT + '/.git/hooks/pre-commit'), ('Write', ROOT + '/sub/.git/config'), ('Write', ROOT + '/x.git/config'),
    ('Bash', 'echo x > .git/hooks/pre-commit'),
    # Docker: cizí prostředky, hostitel, obejití parseru
    ('Bash', 'docker system prune'), ('Bash', 'docker image prune -a'), ('Bash', 'docker system df'),
    ('Bash', 'docker stop cizi-app'), ('Bash', 'docker rm cizi-db'), ('Bash', 'docker rm -f cizi-db pp-dev'),
    ('Bash', 'docker logs cizi-db'), ('Bash', 'docker logs -f cizi-db'), ('Bash', 'docker exec cizi-db psql'),
    ('Bash', 'docker exec -it cizi-db sh'), ('Bash', 'docker exec -u root pp-dev sh'), ('Bash', 'docker inspect cizi-app'),
    ('Bash', 'docker rmi postgres:16'), ('Bash', 'docker stop $X'), ('Bash', 'docker -H tcp://1.2.3.4 stop pp-dev'),
    ('Bash', 'docker --context x ps'), ('Bash', 'DOCKER_HOST=tcp://x docker ps'), ('Bash', 'docker ps -aq | xargs docker rm -f'),
    ('Bash', 'env docker rm cizi-db'), ('Bash', 'sh -c "docker rm cizi-db"'),
    ('Bash', 'docker compose down'), ('Bash', 'docker compose -p cizi down'), ('Bash', 'docker compose -p pp-dev down'),
    ('Bash', 'docker compose -f /x/compose.yml -p pp-dev up'), ('Bash', 'docker compose -f docker/jiny.yml -p pp-dev up'),
    ('Bash', DC + 'run -v /:/h pp-dev ls'), ('Bash', DC + 'run -itv /:/h pp-dev ls'), ('Bash', DC + 'exec -u root pp-dev sh'),
    ('Bash', DC + 'exec cizi-db sh'), ('Bash', DC + 'exec pp-dev echo $(cat x)'),
    ('Bash', DC + 'exec pp-dev echo `id`'), ('Bash', 'docker exec pp-dev echo $HOME'),
    ('Bash', DC + 'exec -v /:/h pp-dev ls'), ('Bash', DC + 'down --rmi all'), ('Bash', DC + 'cp pp-dev:/etc/passwd x'),
    ('Bash', 'docker run --rm --name pp-x --label project=prazska-poust -v "$PWD/..:/m" alpine'),
    ('Bash', 'docker run -itv /:/h --name pp-a --label project=prazska-poust alpine'),
    ('Bash', 'docker run --rm python:3.12-slim true'), ('Bash', 'docker build -t pp-x .'),
    ('Bash', 'docker volume create --opt device=/ pp-x'), ('Bash', 'docker context use jiny'),
    ('Bash', 'docker volume rm cizi-vol'), ('Bash', 'docker cp cizi-db:/etc/passwd x'),
    # git
    ('Bash', 'git push --force origin main'), ('Bash', 'git push -fu origin main'), ('Bash', 'git push -u origin main'),
    ('Bash', 'git push -d origin x'), ('Bash', 'git push origin :x'), ('Bash', 'git push origin +main'),
    ('Bash', 'git push upstream main'), ('Bash', 'git push https://example.com/x.git main'),
    ('Bash', 'git -C . push -f origin main'), ('Bash', 'git -c core.pager=sh log'), ('Bash', 'git --git-dir=/x status'),
    ('Bash', 'git remote add x https://example.com/x.git'), ('Bash', 'git remote -v set-url origin https://example.com/x'),
    ('Bash', 'git config --global user.name x'), ('Bash', 'git config core.pager "sh -c x"'),
    ('Bash', 'git config remote.origin.url https://example.com/x'), ('Bash', 'git rebase -x "sh evil.sh" HEAD~1'),
    ('Bash', 'git bisect run sh evil.sh'), ('Bash', 'git submodule foreach "sh evil.sh"'),
    ('Bash', 'git difftool --no-prompt -x "sh evil.sh"'), ('Bash', 'git fetch --upload-pack="sh evil.sh" origin'),
    ('Bash', 'git grep -Osh x'), ('Bash', 'git init --template=tpl sub'), ('Bash', 'git credential fill'),
    ('Bash', 'git diff --no-index /etc/hosts /dev/null'), ('Bash', 'git diff --output=x'),
    ('Bash', 'git clone file:///x/jiny-projekt y'), ('Bash', 'GIT_SSH_COMMAND="sh evil.sh" git fetch origin'),
    ('Bash', 'GIT_CONFIG_COUNT=1 git status'),
    # gh
    ('Bash', 'gh repo delete pavelxrakusan/prazska-poust'), ('Bash', 'gh repo edit --visibility private'),
    ('Bash', 'gh api -X DELETE repos/pavelxrakusan/prazska-poust'), ('Bash', 'gh api repos/jiny/repo'),
    ('Bash', 'gh api repos/pavelxrakusan/prazska-poust-jiny/x'), ('Bash', 'gh auth token'),
    ('Bash', 'gh auth status --show-token'), ('Bash', 'gh auth status -t'), ('Bash', 'gh pr list -R jiny/repo'),
    ('Bash', 'gh pr merge 1'), ('Bash', 'gh issue comment https://github.com/cizi/repo/issues/1 -b x'),
    ('Bash', 'gh repo sync cizi/repo'), ('Bash', 'gh workflow run x'), ('Bash', 'GH_REPO=cizi/repo gh pr list'),
    # systém
    ('Bash', 'sudo ls'), ('Bash', 'brew install x'), ('Bash', 'npm install -g x'), ('Bash', 'pip install x'),
    ('Bash', 'pkill python'), ('Bash', 'crontab -l'), ('Bash', 'chflags nouchg x'),
    ('Bash', 'supabase projects delete ryfhbzotchnirkbtslzf'), ('Bash', 'supabase db push'),
    # MCP
    ('mcp__plugin_supabase_supabase__execute_sql', {'project_id': 'jiny', 'query': 'select 1'}),
    ('mcp__plugin_supabase_supabase__execute_sql', {'query': 'select 1'}),
    ('mcp__plugin_supabase_supabase__list_projects', {}),
    ('mcp__plugin_github_github__get_file_contents', {'owner': 'x', 'repo': 'y', 'path': 'a'}),
    ('mcp__plugin_github_github__create_repository', {'name': 'x'}),
    ('mcp__plugin_github_github__create_gist', {'files': {}}),
    ('mcp__plugin_github_github__merge_pull_request', {'owner': 'pavelxrakusan', 'repo': 'prazska-poust', 'pullNumber': 1}),
    ('mcp__claude-in-chrome__navigate', {'url': 'file:///etc/passwd'}),
    ('mcp__claude_ai_Gmail__send_message', {'to': 'x'}), ('mcp__plugin_neon_neon__run_sql', {'sql': 'x'}),
    # selhání
    ('Read', {'file_path': 'a\0b'}),
]


def run(tool, arg):
    if isinstance(arg, dict):
        inp = arg
    elif tool == 'Bash':
        inp = {'command': arg}
    else:
        inp = {'file_path': arg}
    d = {'tool_name': tool, 'tool_input': inp, 'cwd': ROOT}
    env = dict(os.environ, CLAUDE_PROJECT_DIR=ROOT, HOME=FAKE_HOME)
    return subprocess.run([sys.executable, GUARD], input=json.dumps(d), capture_output=True, text=True, env=env).returncode


def main():
    bad = []
    for t, a in ALLOW:
        if run(t, a) != 0:
            bad.append('mělo projít:   %s %s' % (t, a))
    for t, a in BLOCK:
        if run(t, a) != 2:
            bad.append('mělo blokovat: %s %s' % (t, a))
    # odemčení: s čerstvým ~/.claude/pp-unlock jde zamčený soubor upravit, se starým ne
    unlock = os.path.join(FAKE_HOME, '.claude', 'pp-unlock')
    os.makedirs(os.path.dirname(unlock), exist_ok=True)
    open(unlock, 'w').close()
    if run('Edit', ROOT + '/.claude/hooks/guard.py') != 0:
        bad.append('odemčení nefunguje')
    old = time.time() - 3600
    os.utime(unlock, (old, old))
    if run('Edit', ROOT + '/.claude/hooks/guard.py') != 2:
        bad.append('prošlé odemčení stále platí')
    total = len(ALLOW) + len(BLOCK) + 2
    for b in bad:
        print(b)
    print('hlídač: %d/%d OK' % (total - len(bad), total))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
