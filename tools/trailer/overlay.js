// Titulky a přechody jako průhledný 2D canvas (PNG s alfa kanálem). Skládá se až na hotové video v 30 fps (build.py),
// takže interpolace snímků 3D scény (15 -> 30 fps) text nekazí. Plán: {W,H,DW,DH,items:[{k:'text'|'rect'|'dim',t0,t1,...}],fades:[{t0,t1,a0,a1,c}]}
window.__ov = (function () {
  var P, cv, g;
  function ease(x) { x = Math.max(0, Math.min(1, x)); return 1 - Math.pow(1 - x, 3); }
  function inout(t, t0, t1, fi, fo) { return Math.min(ease((t - t0) / fi), ease((t1 - t) / fo)); }
  return {
    init: function (plan) { P = plan; cv = document.createElement('canvas'); cv.width = P.W; cv.height = P.H; g = cv.getContext('2d'); },
    draw: function (tg) {
      var W = P.W, Hh = P.H, DW = P.DW || W, DH = P.DH || Hh, SC = W / DW, any = false, i;
      g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, Hh);
      for (i = 0; i < P.items.length; i++) {
        var it = P.items[i]; if (tg < it.t0 || tg > it.t1) continue;
        any = true;
        var a = inout(tg, it.t0, it.t1, it.fi || .45, it.fo || .4), u = ease((tg - it.t0) / (it.fi || .45));
        g.save(); g.setTransform(SC, 0, 0, SC, 0, 0);
        if (it.k === 'dim') {
          var gr = g.createLinearGradient(0, 0, 0, DH); gr.addColorStop(0, 'rgba(6,4,3,' + (it.a0 * a) + ')'); gr.addColorStop(.5, 'rgba(6,4,3,' + (it.a1 * a) + ')'); gr.addColorStop(1, 'rgba(6,4,3,' + (it.a0 * a) + ')');
          g.fillStyle = gr; g.fillRect(0, 0, DW, DH);
        } else if (it.k === 'rect') {
          g.globalAlpha = a * (it.a == null ? 1 : it.a); g.fillStyle = it.c;
          var rx = it.x - it.w * (it.grow ? u : 1) * (it.align === 'center' ? .5 : 0); g.fillRect(rx, it.y - (it.cy ? it.h / 2 : 0) + (1 - u) * (it.dy || 0), it.w * (it.grow ? u : 1), it.h);
        } else if (it.k === 'text') {
          g.globalAlpha = a; g.textAlign = it.align || 'left'; g.textBaseline = 'alphabetic';
          g.font = (it.wt || 700) + ' ' + it.size + 'px ' + (it.font || '"Liberation Sans", Arial, Helvetica, sans-serif');
          var sp = it.sp0 != null ? it.sp0 + (it.sp - it.sp0) * ease((tg - it.t0) / (it.spd || 1.6)) : (it.sp || 0);
          g.letterSpacing = sp + 'px';
          var tx = it.x, ty = it.y + (1 - u) * (it.dy == null ? 26 : it.dy);
          if (it.align === 'center' && sp) tx += sp / 2;   // letterSpacing přidává mezeru i za posledním znakem
          if (it.glow) { g.shadowColor = it.glow; g.shadowBlur = it.size * .5; }
          else { g.shadowColor = 'rgba(0,0,0,.85)'; g.shadowBlur = it.size * .35; g.shadowOffsetY = it.size * .05; }
          g.fillStyle = it.c || '#fff'; g.fillText(it.text, tx, ty);
          if (!it.glow) g.fillText(it.text, tx, ty);   // druhý průchod zesílí stín a text drží na světlém pozadí
          if (it.glow) { g.shadowBlur = 0; g.fillText(it.text, tx, ty); }
        }
        g.restore();
      }
      g.setTransform(1, 0, 0, 1, 0, 0);
      for (i = 0; i < P.fades.length; i++) {
        var f = P.fades[i]; if (tg < f.t0 || tg > f.t1) continue;
        var al = f.a0 + (f.a1 - f.a0) * (tg - f.t0) / Math.max(1e-6, f.t1 - f.t0);
        if (al <= 0.003) continue;
        any = true; g.globalAlpha = Math.max(0, Math.min(1, al)); g.fillStyle = f.c || '#000'; g.fillRect(0, 0, W, Hh);
      }
      g.globalAlpha = 1;
      return any ? cv.toDataURL('image/png') : null;
    }
  };
})();
