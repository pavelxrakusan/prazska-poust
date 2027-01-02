"""Generátor hlasových hlášek hry (Pocket TTS Czech, CC BY 4.0) -> assets/sounds/voice/<hlas>/<hash>.ogg + MANIFEST.json.

Spuštění v kontejneru pp-dev z kořene projektu (závislosti v .cache/tts/pylib, viz tools/tts/install.sh):
  node tools/tts/extract_texts.cjs > .cache/tts/texts.json      (na Macu, jednou po změně hlášek)
  python tools/tts/gen_voice.py [--only radio,pra] [--limit N] [--out cesta]
Už vygenerované soubory (podle hashe textu a hlasu) se přeskočí, takže běh jde přerušit a znovu spustit.
Hlasy: pra (Horák), poust (Jarmila), syn (Syndikát), radio (herní hlas: rádio misí a události).
Texty s dynamickými částmi se nevyrábí (hra pro ně použije Web Speech).
"""
import os, sys, json, hashlib, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tts_common import *
import numpy as np
import soundfile as sf
from scipy import signal

VOICES = {   # klíč hlasu -> vzorek mluvčího z modelu
    'pra': 'cs_m_zenisek',
    'poust': 'cs_f_nytrova',
    'syn': 'cs_m_rykala',
    'radio': 'cs_m_eybert',
}
# události (klíč -> text); hra se na ně odkazuje přes manifest "events"
EVENTS = {
    'built': 'Stavba dokončena.',
    'unit': 'Jednotka připravena.',
    'attack': 'Základna je pod útokem.',
    'short_cukru': 'Nedostatek cukru.',
    'short_vody': 'Nedostatek vody.',
    'short_paliva': 'Nedostatek paliva.',
    'dry_w': 'Došla voda.',
    'dry_f': 'Došel benzín.',
    'dry_wf': 'Došel benzín i voda.',
    'capture': 'Území dobyto.',
    'lost': 'Ztratili jsme pozici.',
    'worm': 'Pozor, červ se blíží!',
    'win_m': 'Mise splněna.',
    'lose_m': 'Mise selhala.',
    'win': 'Vítězství!',
    'lose': 'Porážka.',
}
SR = 24000


def h10(voice, text):
    return hashlib.sha1((voice + '\n' + text).encode('utf-8')).hexdigest()[:10]


def fx(a, voice):
    """Rádiový filtr. Herní hlas (radio) = plná vysílačka, velitelé = čistší s lehkým nádechem."""
    rng = np.random.RandomState(7)
    if voice == 'radio':
        lo, hi, drive, noise = 300., 3400., 2.2, .012
    else:
        lo, hi, drive, noise = 160., 6500., 1.25, .004
    sos = signal.butter(4, [lo, hi], btype='band', fs=SR, output='sos')
    a = signal.sosfilt(sos, a)
    a = a / (np.sqrt(np.mean(a ** 2)) + 1e-9) * .12              # hrubá normalizace
    a = np.tanh(a * drive * 2.5) / np.tanh(drive * 2.5) * .6     # lehké zkreslení / komprese špiček
    n = signal.sosfilt(signal.butter(2, [lo, hi], btype='band', fs=SR, output='sos'), rng.randn(len(a)))
    a = a + n * noise
    return a


def finish(a):
    """Ořez ticha, krátké náběhy, normalizace hlasitosti (RMS ~ -20 dBFS, špička max -1 dB)."""
    thr = .008
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx):
        a = a[max(0, idx[0] - int(.05 * SR)): idx[-1] + int(.12 * SR)]
    f = int(.008 * SR)
    a[:f] *= np.linspace(0, 1, f)
    f2 = int(.06 * SR)
    a[-f2:] *= np.linspace(1, 0, f2)
    rms = np.sqrt(np.mean(a ** 2)) + 1e-9
    a = a * (.1 / rms)
    pk = np.max(np.abs(a))
    if pk > .89:
        a = a * (.89 / pk)
    return a.astype('float32')


def save_ogg(path, a):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sf.write(path, a, SR, format='OGG', subtype='OPUS', compression_level=0.9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--out', default=os.path.join(ROOT, 'assets', 'sounds', 'voice'))
    ap.add_argument('--dry', action='store_true')
    args = ap.parse_args()
    T = json.load(open(os.path.join(CACHE, 'texts.json'), encoding='utf-8'))
    jobs = {v: [] for v in VOICES}
    for fac, L in T['hero'].items():
        if fac in jobs:
            jobs[fac] += L
    jobs['radio'] += T['radio'] + list(EVENTS.values())
    only = [x for x in args.only.split(',') if x]
    if args.dry:
        for v, L in jobs.items():
            print(v, len(L), sum(map(len, L)))
        return
    model = load()
    mp = os.path.join(args.out, 'MANIFEST.json')
    man = json.load(open(mp, encoding='utf-8')) if os.path.exists(mp) else {}
    files = man.get('files', {})
    tot_t = 0.; tot_a = 0.
    for v, L in jobs.items():
        if only and v not in only:
            continue
        st = model.get_state_for_audio_prompt(voice_path(VOICES[v]))
        todo = L[:args.limit] if args.limit else L
        for i, tx in enumerate(dict.fromkeys(todo)):
            key = h10(v, tx)
            rel = '%s/%s.ogg' % (v, key)
            p = os.path.join(args.out, rel)
            if os.path.exists(p) and rel in files:
                continue
            a, sr, dt, warn = synth_text(model, st, tx)
            assert sr == SR
            if warn:
                print('  POZOR, možná ořezané: %r' % warn, flush=True)
            a = finish(fx(a, v))
            save_ogg(p, a)
            files[rel] = {'voice': v, 'text': tx, 'sec': round(len(a) / SR, 2)}
            tot_t += dt; tot_a += len(a) / SR
            print('%s %d/%d %.1fs audio, %.1fs gen: %s' % (v, i + 1, len(todo), len(a) / SR, dt, tx[:50]), flush=True)
            if i % 10 == 9:
                json.dump({'files': files}, open(mp, 'w', encoding='utf-8'), ensure_ascii=False)
    # manifest: sha256, velikost, mapování text -> soubor
    for rel, m in files.items():
        p = os.path.join(args.out, rel)
        if os.path.exists(p):
            b = open(p, 'rb').read()
            m['sha256'] = hashlib.sha256(b).hexdigest()
            m['bytes'] = len(b)
    by = {v: {} for v in VOICES}
    for rel, m in files.items():
        by[m['voice']][m['text']] = rel
    ev = {k: 'radio/' + h10('radio', t) + '.ogg' for k, t in EVENTS.items()}
    out = {
        'model': 'Pocket TTS Czech (vvolhejn/pocket-tts-czech, 6 vrstev, revize ' + REV[:7] + ')',
        'license': 'CC BY 4.0',
        'attribution': 'Model Pocket TTS Czech (autor vvolhejn, architektura Kyutai Pocket TTS), trénovaný na korpusu ParCzech4Speech (ÚFAL, Univerzita Karlova, CC BY 4.0); hlasové vzorky mluvčích z téhož korpusu.',
        'voices': VOICES,
        'format': 'OGG Opus mono 24 kHz',
        'events': ev,
        'texts': by,
        'files': files,
    }
    json.dump(out, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
    size = sum(m.get('bytes', 0) for m in files.values())
    print('hotovo: %d souborů, %.2f MB; tato dávka %.0f s audia za %.0f s' % (len(files), size / 1e6, tot_a, tot_t))


if __name__ == '__main__':
    main()
