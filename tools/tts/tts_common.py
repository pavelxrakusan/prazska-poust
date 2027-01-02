"""Společné pomůcky pro generování hlasu (Pocket TTS Czech). Běží v kontejneru pp-dev, závislosti v .cache/tts/pylib."""
import os, sys, time, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
CACHE = os.path.join(ROOT, '.cache', 'tts')
sys.path.insert(0, os.path.join(CACHE, 'pylib'))
os.environ.setdefault('HF_HOME', os.path.join(CACHE, 'hf'))

REV = '7c1fbd0acba765617749dd17f3dbddc2be791cc7'   # revize modelu z README (czech.yaml)
CONFIG = 'hf://vvolhejn/pocket-tts-czech/czech.yaml@' + REV
VOICE_URL = 'https://huggingface.co/vvolhejn/pocket-tts-czech/resolve/' + REV + '/voices/%s.wav'


def voice_path(name):
    d = os.path.join(CACHE, 'voices')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name + '.wav')
    if not os.path.exists(p):
        urllib.request.urlretrieve(VOICE_URL % name, p)
    return p


def load(temp=None):
    import torch
    torch.set_num_threads(int(os.environ.get('TTS_THREADS', '4')))
    from pocket_tts import TTSModel
    return TTSModel.load_model(config=CONFIG, temp=temp)


def synth(model, state, text):
    """Vrátí (numpy float32 mono, sample_rate, doba generování s)."""
    t = time.time()
    a = model.generate_audio(state, text)
    return a.squeeze().cpu().numpy().astype('float32'), model.sample_rate, time.time() - t


def split_sentences(text):
    """Model po první větě často ukončí generování (EOS), proto se každá věta generuje zvlášť."""
    import re
    return [x for x in re.split(r'(?<=[.!?…])\s+', text.strip()) if x]


def synth_text(model, state, text, pause=0.22):
    """Po větách, mezi nimi krátká pauza. Vrátí (numpy float32, sample_rate, doba s, varování)."""
    import numpy as np
    parts, warn, total = [], [], 0.
    for snt in split_sentences(text):
        a, sr, dt = synth(model, state, snt)
        total += dt
        if len(snt) > 25 and len(a) / sr / len(snt) < 0.035:
            warn.append(snt)
        parts.append(a)
        parts.append(np.zeros(int(pause * sr), dtype='float32'))
    return np.concatenate(parts[:-1]), sr, total, warn
