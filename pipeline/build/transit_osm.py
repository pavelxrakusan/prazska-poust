"""OSM výřez pro dopravu beta2 (ODbL): koleje metra (tunel/most/povrch) a trasa D (railway=construction/proposed + subway).

Zdroj .cache/beta2/osm/Prag.osm.pbf (BBBike, ODbL). Potřebuje pyosmium (.cache/pylib). Výsledek (pickle) v
.cache/beta2/transit_src/osm_extract.pkl.
"""
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402
import osmium  # noqa: E402

PBF = os.path.join(crs.ROOT, '.cache', 'beta2', 'osm', 'Prag.osm.pbf')
CACHE = os.path.join(crs.ROOT, '.cache', 'beta2', 'transit_src', 'osm_extract.pkl')
D_NAMES = {'Náměstí Míru', 'Nusle', 'Pankrác', 'Ryšánka', 'Nádraží Krč', 'Nemocnice Krč', 'Nové Dvory', 'Libuš', 'Písnice',
           'Depo Písnice'}


def _is_d(t):
    r = t.get('railway')
    if r not in ('construction', 'proposed'):
        return False
    vals = (t.get('proposed'), t.get('proposed:railway'), t.get('construction'), t.get('construction:railway'))
    return 'subway' in vals or t.get('name') == 'Metro D'


class _H(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.subway = []   # koleje metra (service None)
        self.d_ways = []
        self.d_nodes = []

    def way(self, w):
        t = {k.k: k.v for k in w.tags}
        r = t.get('railway')
        if r == 'subway' and not t.get('service'):
            pts = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
            if len(pts) > 1:
                self.subway.append({'id': w.id, 'pts': pts, 'tunnel': t.get('tunnel', ''), 'bridge': t.get('bridge', ''),
                                    'layer': t.get('layer', '')})
        elif _is_d(t):
            pts = [(n.lon, n.lat) for n in w.nodes if n.location.valid()]
            ids = [n.ref for n in w.nodes]
            if len(pts) > 1:
                self.d_ways.append({'id': w.id, 'pts': pts, 'nodes': ids, 'railway': r, 'service': t.get('service', ''),
                                    'tunnel': t.get('tunnel', ''), 'bridge': t.get('bridge', ''), 'layer': t.get('layer', ''),
                                    'name': t.get('name', ''), 'oneway': t.get('oneway', '')})

    def node(self, n):
        t = {k.k: k.v for k in n.tags}
        if t.get('name') in D_NAMES and t.get('railway') in ('proposed', 'construction') \
                and (t.get('station') == 'subway' or 'station' in (t.get('proposed'), t.get('construction'))) \
                and t.get('tram') != 'yes':
            self.d_nodes.append({'id': n.id, 'name': t['name'], 'lon': n.location.lon, 'lat': n.location.lat,
                                 'railway': t['railway'], 'depth': t.get('depth', ''), 'layer': t.get('layer', ''),
                                 'old_name': t.get('old_name', t.get('was:proposed:name', '')),
                                 'wikidata': t.get('wikidata', '')})


def extract(force=False):
    key = os.path.getsize(PBF)
    if not force and os.path.exists(CACHE):
        d = pickle.load(open(CACHE, 'rb'))
        if d.get('pbf_size') == key:
            return d
    h = _H()
    h.apply_file(PBF, locations=True)
    d = {'pbf_size': key, 'subway': h.subway, 'd_ways': h.d_ways, 'd_nodes': h.d_nodes}
    pickle.dump(d, open(CACHE, 'wb'), protocol=4)
    return d


def to_world(pts):
    a = np.asarray(pts, dtype=np.float64)
    x, z = crs.lonlat_to_world(a[:, 0], a[:, 1])
    return np.stack([x, z], axis=1)


if __name__ == '__main__':
    d = extract(force='--force' in sys.argv)
    print('kolejí metra:', len(d['subway']), 'D cest:', len(d['d_ways']), 'D uzlů:', len(d['d_nodes']))
