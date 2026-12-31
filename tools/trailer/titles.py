"""Titulky reelů a traileru jako DOM překryv (písmo hry Archivo). Společné pro capture.py (titulky přímo ve snímku) a compose.py (titulky zvlášť pro každý formát).

Styly: act, landmark, end, card, bonus, perk (karta výhody: kick = dominanta, text = výhoda velkým písmem, sub = účinek; vzhled jako bonus). Barvy a písmo z css/ui.css: pískovec #E9DDC6, zlatá #D6AE55, prach #A89B86.
Bezpečné zóny (Instagram: nahoře ~250 px a dole ~420 px z 1920): 9:16 svisle 0,13–0,78, proto act ~0,36, card ~0,27, landmark a bonus ~0,62–0,64, end ~0,46.
Formát `fmt`: '9x16' (a '1x1' = master, velikosti jako 9x16), '4x5' (velikosti jako 9x16, jiné svislé polohy), '16x9'. `u` = měřítko (výstup / 1080 px šířky 9x16 resp. 1920 px 16x9).
"""

# výchozí svislá poloha (zlomek výšky) podle formátu a stylu; u act/end/card je to střed bloku, u landmark/bonus horní okraj
YDEF = {
    '9x16': {'act': .36, 'end': .46, 'landmark': .64, 'card': .27, 'bonus': .60, 'perk': .56},
    '1x1': {'act': .36, 'end': .46, 'landmark': .64, 'card': .27, 'bonus': .60, 'perk': .56},
    '4x5': {'act': .40, 'end': .48, 'landmark': .70, 'card': .26, 'bonus': .64, 'perk': .60},
    '16x9': {'act': .40, 'end': .50, 'landmark': .70, 'card': .30, 'bonus': .66, 'perk': .62},
}


def css(fmt, u):
    px = lambda n: '%.1fpx' % (n * u)
    w = fmt == '16x9'
    base = ("#rt{position:fixed;left:0;top:0;width:100vw;height:100vh;z-index:99999;pointer-events:none;font-family:'Archivo',sans-serif;color:#E9DDC6;overflow:hidden}"
            "#rt .it{position:absolute;display:none}"
            "#rt .dim{position:absolute;inset:0;opacity:0}"
            "#rt .ctr{left:0;right:0;flex-direction:column;align-items:center;text-align:center}"
            "#rt .sh{text-shadow:0 %s %s rgba(0,0,0,.6),0 0 %s rgba(0,0,0,.5)}"
            "#rt .ak{font-weight:800;font-size:%s;letter-spacing:.07em;line-height:1.05;text-transform:uppercase;text-wrap:balance;max-width:90%%}"
            "#rt .as{font-weight:600;font-size:%s;letter-spacing:.05em;line-height:1.15;color:#D6AE55;margin-top:%s;text-wrap:balance;max-width:88%%}"
            "#rt .ln{height:%s;background:#D6AE55;box-shadow:0 0 %s rgba(214,174,85,.55)}"
            "#rt .lm{left:%s;flex-direction:column;align-items:flex-start;max-width:78%%}"
            "#rt .lt{font-weight:700;font-size:%s;letter-spacing:.012em;line-height:1.08;text-wrap:balance}"
            "#rt .ls{font-weight:500;font-size:%s;letter-spacing:.04em;line-height:1.2;color:#C9BBA2;margin-top:%s}"
            "#rt .el{font-weight:800;font-size:%s;letter-spacing:.015em;line-height:1.05;white-space:nowrap}"
            "#rt .es{font-weight:600;font-size:%s;letter-spacing:.012em;color:#ffe9b8;margin-top:%s}"
            "#rt .eu{font-weight:600;font-size:%s;letter-spacing:.03em;margin-top:%s}"
            ) % (px(3), px(14), px(3), px(104 if not w else 104), px(54 if not w else 46), px(22), px(4), px(10), px(84 if not w else 140),
                 px(66 if not w else 58), px(34 if not w else 30), px(12), px(132 if not w else 120), px(58 if not w else 50), px(30),
                 px(38 if not w else 38), px(28))
    card = ("#rt .cdk{font-weight:800;font-size:%s;letter-spacing:.2em;text-transform:uppercase;color:#D6AE55;line-height:1.1;white-space:nowrap}"
            "#rt .cdt{font-weight:800;font-size:%s;letter-spacing:.008em;line-height:1.02;margin-top:%s;text-wrap:balance}"
            "#rt .cds{font-weight:500;font-size:%s;letter-spacing:.03em;line-height:1.22;color:#E9DDC6;margin-top:%s;text-wrap:balance}"
            ) % (px(34 if not w else 28), px(118 if not w else 96), px(14), px(48 if not w else 38), px(8))
    # styl bonus (zóny dominant): zlatý popisek (dominanta · dobyto, smí se zalomit), název bonusu velký, čára, hodnota bonusu (smí mít dva až tři řádky)
    bonus = ("#rt .bk{font-weight:800;font-size:%s;letter-spacing:.12em;text-transform:uppercase;color:#D6AE55;line-height:1.2;text-wrap:balance;max-width:%s}"
             "#rt .bt{font-weight:800;font-size:%s;letter-spacing:.008em;line-height:1.02;margin-top:%s;text-wrap:balance}"
             "#rt .bs{font-weight:600;font-size:%s;letter-spacing:.02em;line-height:1.22;color:#E9DDC6;margin-top:%s;text-wrap:balance;max-width:%s}"
             ) % (px(27 if not w else 24), '92%' if not w else '100%', px(100 if not w else 84), px(12), px(40 if not w else 33), px(4), '92%' if not w else '100%')
    return base + card + bonus


def default_y(fmt, st):
    return YDEF.get(fmt, YDEF['9x16'])[st]


def spec(titles, fmt):
    out = []
    for T in titles:
        st = T.get('style', 'landmark')
        out.append(dict(t0=T['t0'], t1=T['t1'], style=st, text=T.get('text', ''), sub=T.get('sub', ''),
                        url=T.get('url', 'pavelxrakusan.github.io/prazska-poust'), fine=T.get('fine', ''),
                        fi=T.get('fi', .45 if st != 'landmark' else .5), fo=T.get('fo', .4),
                        y=T.get('y', default_y(fmt, st)), kick=T.get('kick', '')))
    return out


def js(u):
    code = """async(S)=>{
      await Promise.all(['800','700','600','500'].map(w=>document.fonts.load(w+' 100px Archivo')));
      const r=document.createElement('div');r.id='rt';document.body.appendChild(r);
      const mk=(c,t)=>{const d=document.createElement('div');d.className=c;if(t!==undefined)d.textContent=t;return d;};
      const els=S.map(s=>{const it=mk('it');const dim=mk('dim');let a=[];
        if(s.style==='act'){it.className='it ctr sh';it.style.top=(s.y*100)+'%';it.style.transform='translateY(-50%)';
          dim.style.background='radial-gradient(ellipse at 50% '+(s.y*100)+'%,rgba(8,6,4,.62),rgba(8,6,4,.18) 70%,rgba(8,6,4,0))';
          const k=mk('ak',s.text),l=mk('ln'),b=mk('as',s.sub);l.style.width=%ACW%;l.style.margin=%ACM%;it.append(k,l,b);a=[k,l,b];}
        else if(s.style==='end'){it.className='it ctr sh';it.style.top=(s.y*100)+'%';it.style.transform='translateY(-50%)';
          dim.style.background='radial-gradient(ellipse at 50% 50%,rgba(8,6,4,.62),rgba(8,6,4,.78))';
          const k=mk('el',s.text||'Pražská poušť'),b=mk('es',s.sub||'Hraj zdarma v prohlížeči'),u=mk('eu',s.url);it.append(k,b,u);
          if(s.fine){const f=mk('eu',s.fine);f.style.fontWeight='500';f.style.opacity='.8';f.style.fontSize='.8em';f.style.maxWidth='90%';f.style.textAlign='center';it.append(f);}a=[k,b,u];}
        else if(s.style==='card'){it.className='it lm sh';it.style.top=(s.y*100)+'%';it.style.transform='translateY(-50%)';it.style.left=%CDL%;
          dim.style.background='radial-gradient(ellipse at 22% '+(s.y*100)+'%,rgba(8,6,4,.58),rgba(8,6,4,0) 72%)';
          const k=s.kick?mk('cdk',s.kick):null,t=mk('cdt',s.text),l=mk('ln'),b=s.sub?mk('cds',s.sub):null;l.style.width=%LNW%;l.style.margin=%CDM%;
          if(k)it.append(k);it.append(t,l);if(b)it.append(b);a=[k,t,l,b].filter(Boolean);}
        else if(s.style==='bonus'||s.style==='perk'){it.className='it lm sh';it.style.top=(s.y*100)+'%';
          dim.style.background='linear-gradient(to top,rgba(8,6,4,.72),rgba(8,6,4,.5) 55%,rgba(8,6,4,0))';dim.style.top=(s.y*100-16)+'%';
          const k=s.kick?mk('bk',s.kick):null,t=mk('bt',s.text),l=mk('ln'),b=s.sub?mk('bs',s.sub):null;l.style.width=%LNW%;l.style.margin=%CDM%;
          if(k)it.append(k);it.append(t,l);if(b)it.append(b);a=[k,t,l,b].filter(Boolean);}
        else{it.className='it lm sh';it.style.top=(s.y*100)+'%';
          dim.style.background='linear-gradient(to top,rgba(8,6,4,.58),rgba(8,6,4,0))';dim.style.top='50%';
          const l=mk('ln'),k=mk('lt',s.text),b=s.sub?mk('ls',s.sub):null;l.style.width=%LNW%;l.style.marginBottom=%LNM%;it.append(l,k);if(b)it.append(b);a=[l,k,b].filter(Boolean);}
        r.appendChild(dim);r.appendChild(it);return {s,it,dim,a};});
      window.__ttl=function(T){let any=false;els.forEach(e=>{const s=e.s;
        let o=Math.max(0,Math.min(1,Math.min((T-s.t0)/s.fi,(s.t1-T)/s.fo)));o=o*o*(3-2*o);
        e.it.style.display=o>0?'flex':'none';e.dim.style.opacity=o;if(o<=0)return;any=true;
        const u=Math.max(0,Math.min(1,(T-s.t0)/(s.fi*1.6)));const g=1-Math.pow(1-u,3);
        e.it.style.opacity=o;
        e.a.forEach((x,i)=>{if(x.classList.contains('ln')){x.style.transform='scaleX('+g+')';x.style.transformOrigin=s.style==='act'?'50% 50%':'0 50%';return;}
          const ug=Math.max(0,Math.min(1,(T-s.t0-i*.12)/(s.fi*1.4)));x.style.transform='translateY('+((1-(1-Math.pow(1-ug,3)))*18)+'px)';});});return any;};
      window.__ttl(-1);}"""
    dims = {'%ACW%': "'%dpx'" % round(300 * u), '%ACM%': "'%dpx auto 0'" % round(24 * u), '%LNW%': "'%dpx'" % round(110 * u), '%LNM%': "'%dpx'" % round(20 * u),
            '%CDL%': "'%dpx'" % round(70 * u), '%CDM%': "'%dpx 0 %dpx'" % (round(22 * u), round(14 * u))}
    for k, v in dims.items():
        code = code.replace(k, v)
    return code


def setup(pg, titles, fmt, u):
    """Vloží překryv #rt do stránky; window.__ttl(sekundy) nastaví průhlednost a posun podle času (a vrátí true, když je něco vidět)."""
    pg.add_style_tag(content=css(fmt, u))
    pg.evaluate(js(u), spec(titles, fmt))
