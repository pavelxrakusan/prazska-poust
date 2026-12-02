// Virtuální hodiny pro deterministický render trailerů (vkládá se jako init script PŘED načtením stránky).
// requestAnimationFrame se neřídí prohlížečem, ale voláním window.__pump(dtMs): jedno volání = přesně jeden snímek hry.
(function () {
  var VT = 1000, q = [], id = 1, cancelled = {};
  window.requestAnimationFrame = function (cb) { var i = id++; q.push([i, cb]); return i; };
  window.cancelAnimationFrame = function (i) { cancelled[i] = 1; };
  performance.now = function () { return VT; };
  var D0 = 1.78e12;
  Date.now = function () { return D0 + VT; };
  window.__vt = function () { return VT; };
  window.__pump = function (dt) {
    VT += dt;
    var cbs = q.splice(0);
    for (var k = 0; k < cbs.length; k++) { if (cancelled[cbs[k][0]]) { delete cancelled[cbs[k][0]]; continue; } cbs[k][1](VT); }
  };
})();
