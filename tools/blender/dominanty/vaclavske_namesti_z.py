"""Václavské náměstí, západní strana (sudá čísla od Palác Euro po č. 66): domy s průčelím do náměstí. Druhá polovina
dominanty vaclavske_namesti (limit souboru 1,5 MiB): stejný kód, origin, osy a terén, viz vaclavske_namesti.py.
Plocha náměstí, východní fronta a dolní konec u Můstku jsou ve vaclavske_namesti.
"""
import vaclavske_namesti as VN
from vaclavske_namesti import GROUND_Y, SOURCE, ATTRIBUTION, view_st  # noqa: F401  (export_lm čte atributy modulu)

ID = 'vaclavske_namesti_z'
BUDGET = 60000

VIEWS = {
    'od_mustku': view_st((12, 2, 7), (400, 6, 14), 30),
    'zapad_vodickova': view_st((330, -14, 2), (330, 40, 16), 24),
    'zapad_stred': view_st((440, -10, 26), (520, 40, 18), 30),
    'shora': view_st((360, 300, 260), (360, 5, 0), 30),
}
REFS = {k: v for k, v in VN.REFS_ALL.items() if k in ('00_odmuzea', '01_kmuzeu', '04_wiehl', '05_melantrich', '08_fenix',
                                                  '10_dummody')}


def build(G, ctx):
    VN.buildings(G, ctx['data'], VN._data(VN.ID))


def preview_context(G, ctx):
    """Jen náhledy a srovnání: plocha náměstí a východní fronta (vaclavske_namesti), do GLB nejde."""
    VN.square(G)
    VN.buildings(G, VN._data(VN.ID), ctx['data'])
