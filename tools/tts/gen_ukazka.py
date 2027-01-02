"""Zkušební dávka k poslechu: suché WAV a varianta s rádiovým filtrem -> .cache/tts/ukazka (+ kopie do tests/out/hlas).
Spuštění v pp-dev z kořene projektu: python tools/tts/gen_ukazka.py (vyžaduje .cache/tts/texts.json, viz gen_voice.py)."""
import os, sys, json, re, shutil, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tts_common import *
import soundfile as sf
import gen_voice as G

OUT = os.path.join(CACHE, 'ukazka')
COPY = os.path.join(ROOT, 'tests', 'out', 'hlas')
PICK = {'pra': 7, 'poust': 7, 'syn': 3, 'radio': 8}


def slug(t):
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')[:32]


def main():
    T = json.load(open(os.path.join(CACHE, 'texts.json'), encoding='utf-8'))
    os.makedirs(OUT, exist_ok=True)
    model = load()
    idx = ['soubor\ttext\tmodel\tvzorek hlasu\tdoba generování (s)\tdélka (s)']
    n = 0
    for v, k in PICK.items():
        L = (T['radio'][::max(1, len(T['radio']) // k)] if v == 'radio' else T['hero'][v])[:k]
        st = model.get_state_for_audio_prompt(voice_path(G.VOICES[v]))
        for tx in L:
            n += 1
            a, sr, dt, _w = synth_text(model, st, tx)
            base = '%02d_%s_%s' % (n, v, slug(tx))
            sf.write(os.path.join(OUT, base + '.wav'), a, sr)
            sf.write(os.path.join(OUT, base + '_radio.wav'), G.finish(G.fx(a.copy(), 'radio')), sr)
            idx.append('%s.wav\t%s\tPocket TTS Czech\t%s\t%.1f\t%.1f' % (base, tx, G.VOICES[v], dt, len(a) / sr))
            print(base, flush=True)
    open(os.path.join(OUT, 'index.txt'), 'w', encoding='utf-8').write('\n'.join(idx) + '\n')
    shutil.rmtree(COPY, ignore_errors=True)
    shutil.copytree(OUT, COPY)
    print('hotovo', n)


if __name__ == '__main__':
    main()
