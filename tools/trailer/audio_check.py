"""Kontrola zvuku bez poslechu: RMS po sekundách, podíl vzorků blízko limitu, spektrogram do PNG.  python tools/trailer/audio_check.py <work-podsložka>"""
import os, sys, wave
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, '.cache', 'pylib'))
import numpy as np
from scipy import signal
from PIL import Image
wd = os.path.join(ROOT, '.cache', 'trailer', 'work', sys.argv[1])
w = wave.open(os.path.join(wd, 'audio.wav')); sr = w.getframerate(); n = w.getnframes()
x = np.frombuffer(w.readframes(n), dtype='<i2').reshape(-1, 2).astype(float) / 32768
m = x.mean(1)
print('délka %.1f s, DC %.4f, podíl |x|>0.95: %.4f%%' % (n / sr, m.mean(), 100 * np.mean(np.abs(x) > .95)))
sec = [20 * np.log10(np.sqrt(np.mean(m[i * sr:(i + 1) * sr] ** 2)) + 1e-9) for i in range(int(n / sr))]
print('RMS dBFS po sekundách:', ' '.join('%d' % round(v) for v in sec))
f, t, S = signal.spectrogram(m, sr, nperseg=2048, noverlap=1024)
S = 10 * np.log10(S + 1e-12); S = np.clip((S + 110) / 80, 0, 1)
idx = np.where(f < 8000)[0]
img = (S[idx][::-1] * 255).astype(np.uint8)
Image.fromarray(img).resize((1600, 500)).save(os.path.join(ROOT, '.cache', 'trailer', 'probe', 'spectrogram.png'))
