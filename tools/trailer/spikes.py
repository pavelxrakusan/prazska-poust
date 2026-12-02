"""Hledá blýskavé snímky (náhlé skoky jasu proti sousedům): python tools/trailer/spikes.py <work-podsložka>"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
import numpy as np
from PIL import Image
wd = os.path.join(ROOT, '.cache', 'trailer', 'work', sys.argv[1], 'frames')
fs = sorted(f for f in os.listdir(wd) if f.endswith('.jpg'))
L = []
for f in fs:
    im = Image.open(os.path.join(wd, f)).convert('L'); im.thumbnail((160, 160))
    a = np.asarray(im, dtype=float); L.append((a.mean(), np.percentile(a, 99)))
L = np.array(L)
bad = []
for i in range(1, len(L) - 1):
    d = L[i, 0] - (L[i - 1, 0] + L[i + 1, 0]) / 2
    if d > 6: bad.append((i, round(d, 1)))
print('podezřelé blesky (index, skok jasu):', bad)
