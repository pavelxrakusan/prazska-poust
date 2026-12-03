#!/usr/bin/env python3
"""Náhledový snímek modelů prostředí vedle sebe (Playwright + Three.js r187 z vendoru + GLTFLoader z addonů).

    python tests/env_preview.py                       # assets/models/env/*.glb -> tests/out/env_preview.png
    python tests/env_preview.py --out X.png --cols 8 soubor1.glb soubor2.gltf ...   # libovolné soubory (cesty od kořene projektu)

Každý model je v buňce zmenšený na stejnou velikost (kvůli čitelnosti), popisek má jméno, trojúhelníky a výšku v metrech.
Soubory se servírují přes page.route (žádný lokální port). Spouštět v kontejneru pp-dev.
"""
import glob
import json
import mimetypes
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://pp.local/'

HTML = r"""<!doctype html><meta charset=utf-8><style>body{margin:0;background:#8fa3b0;font:11px sans-serif;overflow:hidden}
#c{position:absolute;left:0;top:0}.l{position:absolute;color:#fff;text-shadow:0 0 3px #000,0 0 3px #000;text-align:center;transform:translate(-50%,0);white-space:nowrap;line-height:12px}</style>
<canvas id=c></canvas><div id=lab></div>
<script type="importmap">{"imports":{"three":"/vendor/three-0.187.0/three.module.js","three/addons/":"/vendor/three-0.187.0/addons/"}}</script>
<script type=module>
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const files=__FILES__, cols=__COLS__, W=__W__, H=__H__;
const rows=Math.ceil(files.length/cols), cw=W/cols, ch=H/rows;
const r=new THREE.WebGLRenderer({canvas:document.getElementById('c'),antialias:true,preserveDrawingBuffer:true});
r.setPixelRatio(1);r.setSize(W,H);r.setScissorTest(true);r.setClearColor(0x8fa3b0,1);
const sc=new THREE.Scene();
sc.add(new THREE.HemisphereLight(0xdde8ff,0x5a5a48,1.6));
const dl=new THREE.DirectionalLight(0xfff0d8,2.6);dl.position.set(-3,5,4);sc.add(dl);
const gl=new GLTFLoader();
const items=[];
let done=0;
// soubor@RRGGBB = model z assets/models/units2 (COLOR_0 je sRGB, materiál 'team' = odstín * barva týmu RRGGBB)
files.forEach((f0,i)=>{const f=f0.split('@')[0],tm=f0.split('@')[1];gl.load('/'+f,g=>{
  const o=g.scene;let tris=0;
  if(tm){o.traverse(m=>{if(!m.isMesh)return;const ca=m.geometry.attributes.color;
    if(ca&&!m.geometry.userData.lin){const n=ca.count,a=new Float32Array(n*3),c=new THREE.Color();for(let k=0;k<n;k++){c.setRGB(ca.getX(k),ca.getY(k),ca.getZ(k),THREE.SRGBColorSpace);a[k*3]=c.r;a[k*3+1]=c.g;a[k*3+2]=c.b;}
      m.geometry.setAttribute('color',new THREE.BufferAttribute(a,3));m.geometry.userData.lin=1;}
    const mt=m.material.clone();if(mt.name==='team')mt.color.setHex(parseInt(tm,16));m.material=mt;});}
  o.traverse(m=>{if(m.isMesh){const ix=m.geometry.index;tris+=(ix?ix.count:m.geometry.attributes.position.count)/3;
    const mats=Array.isArray(m.material)?m.material:[m.material];
    mats.forEach(mt=>{if(mt.vertexColors)mt.flatShading=true;mt.side=THREE.DoubleSide;mt.needsUpdate=true;});
    if(!m.geometry.attributes.normal)m.geometry.computeVertexNormals();}});
  const b=new THREE.Box3().setFromObject(o);const s=b.getSize(new THREE.Vector3()),c=b.getCenter(new THREE.Vector3());
  items[i]={o,b,s,c,tris,f:f0};if(++done===files.length)go();
},undefined,e=>{console.error('load',f,e);items[i]=null;if(++done===files.length)go();});});
function go(){
  const lab=document.getElementById('lab');
  items.forEach((it,i)=>{if(!it)return;
    const cx=i%cols,cy=Math.floor(i/cols);
    const m=Math.max(it.s.x,it.s.y,it.s.z)||1;
    const cam=new THREE.OrthographicCamera(-1,1,1,-1,0.01,100);
    const asp=cw/ch;const half=m*0.62;
    cam.left=-half*asp;cam.right=half*asp;cam.top=half;cam.bottom=-half;
    const tg=it.c.clone();cam.position.set(tg.x+m*1.4,tg.y+m*1.1,tg.z+m*2.0);cam.lookAt(tg);cam.updateProjectionMatrix();
    sc.add(it.o);
    r.setViewport(cx*cw,H-(cy+1)*ch,cw,ch);r.setScissor(cx*cw,H-(cy+1)*ch,cw,ch);r.render(sc,cam);
    sc.remove(it.o);
    const d=document.createElement('div');d.className='l';d.style.left=(cx*cw+cw/2)+'px';d.style.top=(cy*ch+ch-26)+'px';
    d.textContent=it.f.split('@')[0].split('/').pop().replace(/\.(glb|gltf)$/,'')+(it.f.indexOf('units2')<0?' (dnes)':'')+' | '+Math.round(it.tris)+' tri | '+it.s.y.toFixed(1)+' m';lab.appendChild(d);
  });
  window.__done=true;
}
</script>"""


def main():
    a = sys.argv[1:]
    out = os.path.join(ROOT, 'tests', 'out', 'env_preview.png')
    cols = 0
    cw = 240
    files = []
    i = 0
    while i < len(a):
        if a[i] == '--out':
            out = os.path.join(ROOT, a[i + 1]) if not os.path.isabs(a[i + 1]) else a[i + 1]
            i += 2
        elif a[i] == '--units2':   # nové modely vozidel: u každé jednotky dnešní model (pokud existuje), nový v týmu 0 (modrá) a 1 (červená)
            mm = json.load(open(os.path.join(ROOT, 'assets', 'models', 'units2', 'MANIFEST.json'), encoding='utf-8'))
            old = {'tank': 'tank', 'htank': 'htank', 'harv': 'truck', 'scout': 'scout', 'raider': 'scout', 'arty': 'truck', 'aav': 'truck', 'heli': 'heli', 'drone': 'drone'}
            out = os.path.join(ROOT, 'tests', 'out', 'units2_preview.png')
            cols = 9
            for f in mm['files']:
                o = old.get(f['unit'])
                files.append('assets/models/%s.glb' % o if o else 'assets/models/units2/' + f['file'] + '@8a8f94')
                files.append('assets/models/units2/%s@2f9bff' % f['file'])
                files.append('assets/models/units2/%s@e0452f' % f['file'])
            i += 1
        elif a[i] == '--cw':   # šířka buňky v px (výchozí 240), pro detail
            cw = int(a[i + 1])
            i += 2
        elif a[i] == '--cols':
            cols = int(a[i + 1])
            i += 2
        else:   # cesty od kořene projektu, povoleny zástupné znaky a {a,b} se nerozvíjí (použij víc argumentů)
            g = sorted(glob.glob(os.path.join(ROOT, a[i])))
            files += [os.path.relpath(x, ROOT) for x in g] if g else [a[i]]
            i += 1
    if not files:
        d = os.path.join(ROOT, 'assets', 'models', 'env')
        mm = json.load(open(os.path.join(d, 'MANIFEST.json'), encoding='utf-8'))
        files = ['assets/models/env/' + f['file'] for f in mm['files']]
    cols = cols or min(len(files), 8)
    rows = (len(files) + cols - 1) // cols
    W, H = cols * cw, rows * round(cw * 260 / 240)
    html = HTML.replace('__FILES__', json.dumps(files)).replace('__COLS__', str(cols)).replace('__W__', str(W)).replace('__H__', str(H))

    def serve(route):
        p = route.request.url[len(BASE):].split('?')[0]
        if p == '' or p == 'index.html':
            return route.fulfill(status=200, content_type='text/html', body=html)
        fp = os.path.normpath(os.path.join(ROOT, p))
        if not fp.startswith(ROOT) or not os.path.isfile(fp):
            return route.fulfill(status=404, body='nf')
        ct = 'model/gltf-binary' if fp.endswith('.glb') else (mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        if fp.endswith('.js'):
            ct = 'text/javascript'
        route.fulfill(status=200, content_type=ct, body=open(fp, 'rb').read())

    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=os.environ.get('CHROME_ARGS', '').split() or None)
        pg = b.new_page(viewport={'width': W, 'height': H})
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route(BASE + '**', serve)
        pg.goto(BASE)
        for _ in range(300):
            if pg.evaluate('window.__done===true'):
                break
            pg.wait_for_timeout(200)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        pg.screenshot(path=out)
        b.close()
    print('náhled:', os.path.relpath(out, ROOT), '(%d modelů)' % len(files))
    if errs:
        print('CHYBY:', errs[:5])
        sys.exit(1)


if __name__ == '__main__':
    main()
