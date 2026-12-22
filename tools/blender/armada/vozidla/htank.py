"""Těžký tank (htank) = Pavlův tank_v2 beze změny (měřítko a vzor stylu pro ostatní)."""
SPEC = {'typ': 'htank', 'kind': 'veh', 'len': 11.43, 'max_w': 6.7, 'tris': 16000, 'nodes': ['head']}


def build(k, coll=None):
    m = k.Model('htank', coll)
    m.copy(k.lib_body())
    m.copy_turret()
    return m
