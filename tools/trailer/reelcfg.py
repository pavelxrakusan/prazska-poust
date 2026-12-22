"""Sdílené načtení sady záběrů pro capture.py, compose.py a encode.py.

  --shots tools/trailer/reels/<jmeno>.json   reel (výstupy frames/<jmeno>_<aspect>, out/<jmeno>_<aspect>.mp4)
  --shots S1,S3                              (stará volba capture.py) jen vybrané záběry výchozí sady shots.json

Bez --shots (nebo se seznamem id) se čte tools/trailer/shots.json a cesty zůstávají jako dřív.
Reel může vynechat "scenes": použijí se scény z shots.json (vlastní scény je přepíšou / doplní).
"""
import os, sys, json

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
T = os.path.join(ROOT, 'docs', 'marketing', 'trailer')


def arg(n, d=None, argv=None):
    argv = sys.argv if argv is None else argv
    return argv[argv.index(n) + 1] if n in argv else d


def reel_path(argv=None):
    v = arg('--shots', None, argv)
    return v if v and v.lower().endswith('.json') else None


def only_ids(argv=None):
    """Jen vybrané záběry: --only T1,T2 (u reelu i výchozí sady) nebo stará podoba --shots S1,S3."""
    v = arg('--only', None, argv)
    if v:
        return v.split(',')
    v = arg('--shots', None, argv)
    return v.split(',') if v and not v.lower().endswith('.json') else None


def load(argv=None):
    """Vrátí (cfg, name); name = None pro výchozí shots.json."""
    base = json.load(open(os.path.join(HERE, 'shots.json'), encoding='utf-8'))
    rp = reel_path(argv)
    if not rp:
        return base, None
    p = rp if os.path.isabs(rp) else os.path.join(ROOT, rp)
    cfg = json.load(open(p, encoding='utf-8'))
    scenes = dict(base['scenes'])
    scenes.update(cfg.get('scenes', {}))
    cfg['scenes'] = scenes
    cfg.setdefault('fps', 30)
    ids = [s['id'] for s in cfg['shots']]
    if len(set(ids)) != len(ids):
        raise SystemExit('reel: id záběrů musí být unikátní')
    for s in cfg['shots']:
        if s['scene'] not in scenes:
            raise SystemExit('reel: záběr %s má neznámou scénu %s' % (s['id'], s['scene']))
        if s.get('cut', 'fade') not in ('hard', 'fade', 'flash'):
            raise SystemExit('reel: záběr %s má neplatné cut %r' % (s['id'], s.get('cut')))
    return cfg, os.path.splitext(os.path.basename(p))[0]


def tag(name, aspect):
    return aspect if name is None else '%s_%s' % (name, aspect)


def frames_dir(name, aspect):
    return os.path.join(T, 'frames', tag(name, aspect))


def total_frames(cfg, fps=30):
    return sum(int(round(s['dur'] * fps)) for s in cfg['shots'])
