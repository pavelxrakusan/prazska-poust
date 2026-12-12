"""Měření, kde test tráví čas (nástroj, není součást all.py):

    docker compose -f docker/compose.yml -p pp-dev exec -T pp-dev python tests/_prof.py tests/models_beta.py [argumenty testu]

Obalí volání Playwrightu (goto, wait_for_timeout, screenshot, evaluate, wait_js, click) a po skončení vypíše součty času
podle druhu a nejdražší jednotlivá volání. Test se spouští nezměněný.
"""
import os, sys, time, runpy, atexit, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import Page

T0 = time.time()
ACC = collections.defaultdict(lambda: [0, 0.0])
TOP = []


def wrap(obj, name, kind=None):
    f = getattr(obj, name)
    kind = kind or name

    def w(*a, **k):
        t = time.time()
        try:
            return f(*a, **k)
        finally:
            d = time.time() - t
            ACC[kind][0] += 1
            ACC[kind][1] += d
            lab = str(a[1] if len(a) > 1 else a[0] if a else '')[:70].replace('\n', ' ')
            TOP.append((d, kind, lab, time.time() - T0))
    setattr(obj, name, w)


for n in ('goto', 'wait_for_timeout', 'screenshot', 'evaluate', 'wait_for_selector', 'eval_on_selector'):
    wrap(Page, n)
import smoke
for n in ('wait_js', 'click'):
    setattr(smoke, n, None)
_w = smoke.__dict__


def prof_fn(name):
    f = getattr(sys.modules['smoke'], name, None)
    return f


# wait_js a click jsou importované přímo ('from smoke import …'), proto se obalí dřív, než je test importuje
import importlib
importlib.reload(smoke)
for n in ('wait_js', 'click'):
    f = getattr(smoke, n)

    def mk(f, n):
        def w(*a, **k):
            t = time.time()
            try:
                return f(*a, **k)
            finally:
                d = time.time() - t
                ACC[n][0] += 1
                ACC[n][1] += d
                TOP.append((d, n, str(a[1] if len(a) > 1 else '')[:70], time.time() - T0))
        return w
    setattr(smoke, n, mk(f, n))


def report():
    tot = time.time() - T0
    print('\n=== PROFIL: celkem %.0f s ===' % tot)
    for k, (n, s) in sorted(ACC.items(), key=lambda x: -x[1][1]):
        print('  %-18s %4d× %7.1f s' % (k, n, s))
    print('--- nejdražší volání (čas, druh, popis, kdy skončilo) ---')
    for d, k, lab, at in sorted(TOP, reverse=True)[:25]:
        print('  %6.1f s  %-16s %-70s @%.0f' % (d, k, lab, at))


atexit.register(report)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
