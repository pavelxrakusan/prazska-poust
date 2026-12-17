"""Zdroj A dominant: IPR Praha „Budovy 3D“ (I3S, Draco) z cache pipeline/fetch/ipr_3d.py.

Geometrie listu: Draco (position relativně ke středu OBB uzlu v EPSG:3857, uv0, color, feature-index).
Feature-index ukazuje do pole atributů uzlu (attributes/f_1/0 = ID_BUD, Int32). Převod: 3857 -> lon/lat
(vzorec) -> S-JTSK -> svět (crs.py); výška z je v metrech (porovnává se s DMR 5G, viz test).

Data base © IPR Praha, CC BY 4.0.
"""
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from pipeline.common import crs  # noqa: E402
import numpy as np  # noqa: E402

CACHE = os.path.join(crs.ROOT, '.cache', 'beta2', 'ipr3d')
LAYER_DIRS = {'budovy': CACHE, 'mosty': os.path.join(CACHE, 'mosty')}
R_MERC = 6378137.0
_NODES = {}


def nodes_by_resource(layer='budovy'):
    if layer not in _NODES:
        out = _NODES[layer] = {}
        d = os.path.join(LAYER_DIRS[layer], 'nodepages')
        for f in sorted(os.listdir(d), key=lambda s: int(s.split('.')[0])):
            with open(os.path.join(d, f), 'rb') as fh:
                for n in json.loads(fh.read())['nodes']:
                    if 'mesh' in n:
                        out[n['mesh']['geometry']['resource']] = n
    return _NODES[layer]


def selection(layer='budovy'):
    with open(os.path.join(LAYER_DIRS[layer], 'selection.json'), encoding='utf8') as f:
        return {int(k): v for k, v in json.load(f).items()}


def merc_to_world(x, y):
    lon = np.degrees(x / R_MERC)
    lat = np.degrees(2 * np.arctan(np.exp(y / R_MERC)) - np.pi / 2)
    return crs.lonlat_to_world(lon, lat)


def _attr_ids(res, layer):
    p = os.path.join(LAYER_DIRS[layer], 'attr', '%d_f1.bin' % res)
    with open(p, 'rb') as f:
        b = f.read()
    n = struct.unpack('<I', b[:4])[0]
    return np.frombuffer(b, dtype='<i4', count=n, offset=4)


_LEAF = {}


def leaf(res, layer='budovy'):
    """Dekódovaný list: dict(pos (V,3) svět x, výška, z; faces (F,3); col (V,4) u8; feat (V,) ID_BUD)."""
    if (layer, res) in _LEAF:
        return _LEAF[(layer, res)]
    import DracoPy
    with open(os.path.join(LAYER_DIRS[layer], 'geom', '%d.drc' % res), 'rb') as f:
        m = DracoPy.decode(f.read())
    node = nodes_by_resource(layer)[res]
    c = node['obb']['center']
    p = np.asarray(m.points, dtype=np.float64)
    mx = p[:, 0] + c[0]
    my = p[:, 1] + c[1]
    h = p[:, 2] + c[2]
    wx, wz = merc_to_world(mx, my)
    fidx = None
    for a in m.attributes:
        if a['attribute_type'] == 4 and a['num_components'] == 1:   # GENERIC = feature-index
            fidx = np.asarray(a['data']).reshape(-1).astype(np.int64)
    ids = _attr_ids(res, layer)
    feat = ids[fidx] if fidx is not None and len(ids) else np.zeros(len(p), dtype=np.int64)
    col = np.asarray(m.colors) if m.colors is not None else np.full((len(p), 4), 255, np.uint8)
    out = dict(pos=np.stack([np.asarray(wx), h, np.asarray(wz)], axis=1), faces=np.asarray(m.faces, dtype=np.int64),
               col=col, feat=feat.astype(np.int64), res=res, layer=layer)
    _LEAF[(layer, res)] = out
    return out


def features_for(lid, layer='budovy'):
    """Všechny budovy (ID_BUD) z listů vybraných pro dominantu: {id: (pos (3V,3) po trojúhelnících, res)}.
    Budova rozdělená do více listů se bere z listu, kde má nejvíc trojúhelníků. Klíč u mostů: ('m', id)."""
    best = {}
    for res, ids in selection(layer).items():
        if lid not in ids:
            continue
        L = leaf(res, layer)
        f = L['faces']
        tri_feat = L['feat'][f[:, 0]]
        order = np.argsort(tri_feat, kind='stable')
        tf = tri_feat[order]
        cuts = np.flatnonzero(np.diff(tf)) + 1
        for grp in np.split(order, cuts):
            if not len(grp):
                continue
            fid = int(tri_feat[grp[0]]) if layer == 'budovy' else ('m', int(tri_feat[grp[0]]))
            tris = L['pos'][f[grp]].reshape(-1, 3)
            if fid not in best or len(tris) > len(best[fid][0]):
                best[fid] = (tris, res)
    return best
