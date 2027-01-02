"""Ukončí rozběhnuté pip/install.sh v kontejneru (jen pomocný nástroj pro instalaci TTS)."""
import os, signal
me = os.getpid()
for p in os.listdir('/proc'):
    if not p.isdigit() or int(p) == me:
        continue
    try:
        c = open('/proc/%s/cmdline' % p, 'rb').read().replace(b'\0', b' ').decode()
    except OSError:
        continue
    if 'pip' in c.split(' ')[0:3].__str__() or 'install.sh' in c or ' pip ' in c or '-m pip' in c:
        if 'stop_pip' in c:
            continue
        print(p, c[:100])
        try:
            os.kill(int(p), signal.SIGTERM)
        except OSError:
            pass
