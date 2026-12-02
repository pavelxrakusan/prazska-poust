"""Výpis procesů v kontejneru (ps tam není): python tools/trailer/ps.py   (zabíjení jen vlastních procesů podle PID: python tools/trailer/ps.py kill PID)"""
import os, sys
if len(sys.argv) > 2 and sys.argv[1] == 'kill':
    os.kill(int(sys.argv[2]), 15); sys.exit(0)
print('loadavg', open('/proc/loadavg').read().strip())
for p in sorted(int(x) for x in os.listdir('/proc') if x.isdigit()):
    try:
        c = open('/proc/%d/cmdline' % p).read().replace('\0', ' ')[:110]
        st = open('/proc/%d/stat' % p).read().split()
    except Exception:
        continue
    if 'render.py' in c or 'chrom' in c[:60].lower() or 'music.py' in c or 'ffmpeg' in c or 'node' in c[:40] or c.startswith('python'):
        print(p, 'ppid', st[3], 'cpu_ticks', int(st[13]) + int(st[14]), c[60:110] if 'chrom' in c[:60].lower() else c)
