"""Kontrola ffmpeg z imageio-ffmpeg: potřebné filtry a kodeky."""
import os, sys, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
import imageio_ffmpeg
ff = imageio_ffmpeg.get_ffmpeg_exe()
for what in ('-filters', '-encoders'):
    out = subprocess.run([ff, '-hide_banner', what], capture_output=True, text=True).stdout
    for n in ('minterpolate', 'overlay', 'loudnorm', 'libx264', 'aac'):
        if (' %s ' % n) in out:
            print(what, 'ok:', n)
print(subprocess.run([ff, '-version'], capture_output=True, text=True).stdout.split('\n')[0])
