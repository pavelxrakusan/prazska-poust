"""Průběh renderu: python3 tools/trailer/progress.py <work-podsložka>  (počet snímků, s/snímek z posledních 20, odhad zbytku)"""
import os, sys, time, json
root = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), '.cache', 'trailer', 'work', sys.argv[1])
fs = sorted(os.listdir(os.path.join(root, 'frames')))
ts = [os.path.getmtime(os.path.join(root, 'frames', f)) for f in fs]
plan = json.load(open(os.path.join(root, 'plan.json')))
total = int(round(plan['dur'] * plan['fps']))
last = ts[-20:]
rate = (last[-1] - last[0]) / max(1, len(last) - 1) if len(last) > 1 else 0
print('%d / %d snímků, %.1f s/snímek (posledních 20), zbývá ~%.0f min, poslední snímek před %.0f s' % (len(fs), total, rate, (total - len(fs)) * rate / 60, time.time() - ts[-1]))
