'use strict';
(function () {
  var $ = function (id) { return document.getElementById(id); };
  function say(id, t) { var e = $(id); e.hidden = !t; e.textContent = t || ''; }
  function reset() { say('serr', ''); say('sok', ''); }
  function tokenOk(t) { return t.length >= 10 && t.length <= 200 && /^[\x21-\x7e]+$/.test(t); }
  if (!PPK.ok()) say('serr', 'Tento prohlížeč nebo adresa nepodporuje šifrování (WebCrypto vyžaduje https).');

  $('verify').addEventListener('click', function () {
    reset();
    var t = $('tok').value.trim();
    if (!tokenOk(t)) { say('serr', 'Vlož API klíč z GoatCounteru.'); return; }
    var end = new Date(); end.setUTCMinutes(0, 0, 0); end = new Date(end.getTime() + 3600e3);
    var start = new Date(end.getTime() - 86400e3);
    var f = function (d) { return d.toISOString().replace(/\.\d+Z$/, 'Z'); };
    say('sok', 'Ověřuji klíč…');
    fetch('https://prazskapoust.goatcounter.com/api/v0/stats/total?start=' + encodeURIComponent(f(start)) + '&end=' + encodeURIComponent(f(end)),
      { headers: { 'Authorization': 'Bearer ' + t }, credentials: 'omit', referrerPolicy: 'no-referrer' })
      .then(function (r) {
        if (r.ok) { say('sok', 'Klíč funguje.'); return; }
        say('sok', ''); say('serr', r.status === 401 || r.status === 403 ? 'GoatCounter klíč odmítl (chyba ' + r.status + ').' : 'GoatCounter vrátil chybu ' + r.status + '.');
      }, function () { say('sok', ''); say('serr', 'Nepodařilo se spojit s GoatCounterem.'); });
  });

  $('setform').addEventListener('submit', function (ev) {
    ev.preventDefault(); reset();
    var t = $('tok').value.trim(), p1 = $('pw1').value, p2 = $('pw2').value;
    if (!PPK.ok()) { say('serr', 'Tento prohlížeč nebo adresa nepodporuje šifrování (WebCrypto vyžaduje https).'); return; }
    if (!tokenOk(t)) { say('serr', 'Vlož API klíč z GoatCounteru.'); return; }
    if (p1.length < 12) { say('serr', 'Heslo musí mít nejméně 12 znaků.'); return; }
    if (p1 !== p2) { say('serr', 'Hesla se neshodují.'); return; }
    PPK.encrypt(t, p1).then(function (obj) {
      $('out').value = JSON.stringify(obj);
      $('result').hidden = false;
      $('tok').value = ''; $('pw1').value = ''; $('pw2').value = '';
      say('sok', 'Hotovo. Obsah key.json je níže.');
    }, function () { say('serr', 'Šifrování se nepovedlo.'); });
  });

  $('dl').addEventListener('click', function () {
    var url = URL.createObjectURL(new Blob([$('out').value + '\n'], { type: 'application/json' }));
    var a = document.createElement('a'); a.href = url; a.download = 'key.json';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 2000);
  });
}());
