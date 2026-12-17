// Deterministická matematika pro multiplayer (fáze 8, úkol 5).
// Port fdlibm 5.3 / FreeBSD msun (Sun Microsystems, volná licence: "Permission to use, copy, modify, and distribute this
// software is freely granted, provided that this notice is preserved.").
// Používá jen sčítání, odčítání, násobení, dělení, Math.sqrt/floor/abs (IEEE-754 přesné, ve všech prohlížečích stejné)
// a čtení/zápis bitů čísla přes Float64Array. Výsledek je ve všech enginech bitově stejný, chyba proti přesné hodnotě < 1 ulp.
// window.PPMATH.install() nahradí Math.sin, cos, tan, atan, atan2, asin, acos, exp, log, pow, hypot, cbrt, log2, log10, sinh, cosh, tanh;
// uninstall() vrátí nativní. Ve hře jednoho hráče se nevolá (nativní Math je rychlejší).
(function () {
  'use strict';
  var F = new Float64Array(1), U = new Uint32Array(F.buffer);
  F[0] = 1;
  var HI = U[1] === 0x3ff00000 ? 1 : 0, LO = 1 - HI;   // pořadí slov podle endianity
  var sqrt = Math.sqrt, floor = Math.floor, fabs = Math.abs;
  function hi(x) { F[0] = x; return U[HI] | 0; }
  function lo(x) { F[0] = x; return U[LO] >>> 0; }
  function mk(h, l) { U[HI] = h; U[LO] = l; return F[0]; }
  function setLo(x, l) { F[0] = x; U[LO] = l; return F[0]; }
  function setHi(x, h) { F[0] = x; U[HI] = h; return F[0]; }
  var P2_1023 = mk(0x7fe00000, 0), P2_M969 = mk(0x03600000, 0);   // 2^1023, 2^-969
  // x * 2^n se správným zaokrouhlením (podle musl)
  function scalbn(x, n) {
    if (n > 1023) { x *= P2_1023; n -= 1023; if (n > 1023) { x *= P2_1023; n -= 1023; if (n > 1023) n = 1023; } }
    else if (n < -1022) { x *= P2_M969; n += 969; if (n < -1022) { x *= P2_M969; n += 969; if (n < -1022) n = -1022; } }
    return x * mk((0x3ff + n) << 20, 0);
  }
  var huge = 1.0e300, tiny = 1.0e-300, two24 = 16777216.0, twon24 = 5.96046447753906250000e-08;

  // ---------- redukce argumentu x mod pi/2 ----------
  var TWO_OVER_PI = [
    0xA2F983, 0x6E4E44, 0x1529FC, 0x2757D1, 0xF534DD, 0xC0DB62, 0x95993C, 0x439041, 0xFE5163, 0xABDEBB, 0xC561B7,
    0x246E3A, 0x424DD2, 0xE00649, 0x2EEA09, 0xD1921C, 0xFE1DEB, 0x1CB129, 0xA73EE8, 0x8235F5, 0x2EBB44, 0x84E99C,
    0x7026B4, 0x5F7E41, 0x3991D6, 0x398353, 0x39F49C, 0x845F8B, 0xBDF928, 0x3B1FF8, 0x97FFDE, 0x05980F, 0xEF2F11,
    0x8B5A0A, 0x6D1F6D, 0x367ECF, 0x27CB09, 0xB74F46, 0x3F669E, 0x5FEA2D, 0x7527BA, 0xC7EBE5, 0xF17B3D, 0x0739F7,
    0x8A5292, 0xEA6BFB, 0x5FB11F, 0x8D5D08, 0x560330, 0x46FC7B, 0x6BABF0, 0xCFBC20, 0x9AF436, 0x1DA9E3, 0x91615E,
    0xE61B08, 0x659985, 0x5F14A0, 0x68408D, 0xFFD880, 0x4D7327, 0x310606, 0x1556CA, 0x73A8C9, 0x60E27B, 0xC08C6B];
  var PIo2 = [
    1.57079625129699707031e+00, /* 0x3FF921FB, 0x40000000 */
    7.54978941586159635335e-08, /* 0x3E74442D, 0x00000000 */
    5.39030252995776476554e-15, /* 0x3CF84698, 0x80000000 */
    3.28200341580791294123e-22, /* 0x3B78CC51, 0x60000000 */
    1.27065575308067607349e-29, /* 0x39F01B83, 0x80000000 */
    1.22933308981111328932e-36, /* 0x387A2520, 0x40000000 */
    2.73370053816464559624e-44, /* 0x36E38222, 0x80000000 */
    2.16741683877804819444e-51  /* 0x3569F31D, 0x00000000 */
  ];
  var KIQ = new Int32Array(20), KF = new Float64Array(20), KFQ = new Float64Array(20), KQ = new Float64Array(20);
  // __kernel_rem_pio2 pro prec=2 (dvojitá přesnost, jk=4); x = tx[0..nx-1], výsledek do y[0], y[1], vrací n&7
  function kernelRemPio2(x, y, e0, nx) {
    var jz, jx, jv, jp, jk, carry, n, i, j, k, m, q0, ih, z, fw;
    var iq = KIQ, f = KF, fq = KFQ, q = KQ, ipio2 = TWO_OVER_PI;
    jk = 4; jp = jk;
    jx = nx - 1;
    jv = ((e0 - 3) / 24) | 0; if (jv < 0) jv = 0;
    q0 = e0 - 24 * (jv + 1);
    j = jv - jx; m = jx + jk;
    for (i = 0; i <= m; i++, j++) f[i] = (j < 0) ? 0.0 : ipio2[j];
    for (i = 0; i <= jk; i++) { for (j = 0, fw = 0.0; j <= jx; j++) fw += x[j] * f[jx + i - j]; q[i] = fw; }
    jz = jk;
    for (;;) {   // recompute
      for (i = 0, j = jz, z = q[jz]; j > 0; i++, j--) {
        fw = (twon24 * z) | 0;
        iq[i] = (z - two24 * fw) | 0;
        z = q[j - 1] + fw;
      }
      z = scalbn(z, q0);
      z -= 8.0 * floor(z * 0.125);
      n = z | 0;
      z -= n;
      ih = 0;
      if (q0 > 0) {
        i = iq[jz - 1] >> (24 - q0); n += i;
        iq[jz - 1] -= i << (24 - q0);
        ih = iq[jz - 1] >> (23 - q0);
      } else if (q0 === 0) ih = iq[jz - 1] >> 23;
      else if (z >= 0.5) ih = 2;
      if (ih > 0) {
        n += 1; carry = 0;
        for (i = 0; i < jz; i++) {
          j = iq[i];
          if (carry === 0) { if (j !== 0) { carry = 1; iq[i] = 0x1000000 - j; } }
          else iq[i] = 0xffffff - j;
        }
        if (q0 > 0) {
          if (q0 === 1) iq[jz - 1] &= 0x7fffff;
          else if (q0 === 2) iq[jz - 1] &= 0x3fffff;
        }
        if (ih === 2) { z = 1.0 - z; if (carry !== 0) z -= scalbn(1.0, q0); }
      }
      if (z === 0.0) {
        j = 0;
        for (i = jz - 1; i >= jk; i--) j |= iq[i];
        if (j === 0) {
          for (k = 1; iq[jk - k] === 0; k++);
          for (i = jz + 1; i <= jz + k; i++) {
            f[jx + i] = ipio2[jv + i];
            for (j = 0, fw = 0.0; j <= jx; j++) fw += x[j] * f[jx + i - j];
            q[i] = fw;
          }
          jz += k;
          continue;
        }
      }
      break;
    }
    if (z === 0.0) {
      jz -= 1; q0 -= 24;
      while (iq[jz] === 0) { jz--; q0 -= 24; }
    } else {
      z = scalbn(z, -q0);
      if (z >= two24) {
        fw = (twon24 * z) | 0;
        iq[jz] = (z - two24 * fw) | 0;
        jz += 1; q0 += 24;
        iq[jz] = fw;
      } else iq[jz] = z | 0;
    }
    fw = scalbn(1.0, q0);
    for (i = jz; i >= 0; i--) { q[i] = fw * iq[i]; fw *= twon24; }
    for (i = jz; i >= 0; i--) {
      for (fw = 0.0, k = 0; k <= jp && k <= jz - i; k++) fw += PIo2[k] * q[i + k];
      fq[jz - i] = fw;
    }
    fw = 0.0;
    for (i = jz; i >= 0; i--) fw += fq[i];
    y[0] = (ih === 0) ? fw : -fw;
    fw = fq[0] - fw;
    for (i = 1; i <= jz; i++) fw += fq[i];
    y[1] = (ih === 0) ? fw : -fw;
    return n & 7;
  }
  var invpio2 = 6.36619772367581382433e-01, /* 0x3FE45F30, 0x6DC9C883 */
    pio2_1 = 1.57079632673412561417e+00,  /* 0x3FF921FB, 0x54400000 */
    pio2_1t = 6.07710050650619224932e-11, /* 0x3DD0B461, 0x1A626331 */
    pio2_2 = 6.07710050630396597660e-11,  /* 0x3DD0B461, 0x1A600000 */
    pio2_2t = 2.02226624879595063154e-21, /* 0x3BA3198A, 0x2E037073 */
    pio2_3 = 2.02226624871116645580e-21,  /* 0x3BA3198A, 0x2E000000 */
    pio2_3t = 8.47842766036889956997e-32; /* 0x397B839A, 0x252049C1 */
  var NPIO2_HW = [
    0x3FF921FB, 0x400921FB, 0x4012D97C, 0x401921FB, 0x401F6A7A, 0x4022D97C, 0x4025FDBB, 0x402921FB, 0x402C463A, 0x402F6A7A,
    0x4031475C, 0x4032D97C, 0x40346B9C, 0x4035FDBB, 0x40378FDB, 0x403921FB, 0x403AB41B, 0x403C463A, 0x403DD85A, 0x403F6A7A,
    0x40407E4C, 0x4041475C, 0x4042106C, 0x4042D97C, 0x4043A28C, 0x40446B9C, 0x404534AC, 0x4045FDBB, 0x4046C6CB, 0x40478FDB,
    0x404858EB, 0x404921FB];
  var TX = new Float64Array(3), Y = new Float64Array(2);
  // __ieee754_rem_pio2: x = n*pi/2 + y[0] + y[1], vrací n
  function remPio2(x, y) {
    var z, w, t, r, fn, e0, i, j, nx, n, ix, hx;
    hx = hi(x); ix = hx & 0x7fffffff;
    if (ix <= 0x3fe921fb) { y[0] = x; y[1] = 0; return 0; }
    if (ix < 0x4002d97c) {   // |x| < 3pi/4
      if (hx > 0) {
        z = x - pio2_1;
        if (ix !== 0x3ff921fb) { y[0] = z - pio2_1t; y[1] = (z - y[0]) - pio2_1t; }
        else { z -= pio2_2; y[0] = z - pio2_2t; y[1] = (z - y[0]) - pio2_2t; }
        return 1;
      } else {
        z = x + pio2_1;
        if (ix !== 0x3ff921fb) { y[0] = z + pio2_1t; y[1] = (z - y[0]) + pio2_1t; }
        else { z += pio2_2; y[0] = z + pio2_2t; y[1] = (z - y[0]) + pio2_2t; }
        return -1;
      }
    }
    if (ix <= 0x413921fb) {   // |x| ~<= 2^19*(pi/2)
      t = fabs(x);
      n = (t * invpio2 + 0.5) | 0;
      fn = n;
      r = t - fn * pio2_1;
      w = fn * pio2_1t;
      if (n < 32 && ix !== NPIO2_HW[n - 1]) { y[0] = r - w; }
      else {
        j = ix >> 20;
        y[0] = r - w;
        i = j - ((hi(y[0]) >> 20) & 0x7ff);
        if (i > 16) {
          t = r; w = fn * pio2_2; r = t - w;
          w = fn * pio2_2t - ((t - r) - w);
          y[0] = r - w;
          i = j - ((hi(y[0]) >> 20) & 0x7ff);
          if (i > 49) {
            t = r; w = fn * pio2_3; r = t - w;
            w = fn * pio2_3t - ((t - r) - w);
            y[0] = r - w;
          }
        }
      }
      y[1] = (r - y[0]) - w;
      if (hx < 0) { y[0] = -y[0]; y[1] = -y[1]; return -n; }
      return n;
    }
    if (ix >= 0x7ff00000) { y[0] = y[1] = x - x; return 0; }
    e0 = (ix >> 20) - 1046;
    z = mk(ix - (e0 << 20), lo(x));
    for (i = 0; i < 2; i++) { TX[i] = z | 0; z = (z - TX[i]) * two24; }
    TX[2] = z;
    nx = 3;
    while (TX[nx - 1] === 0.0) nx--;
    n = kernelRemPio2(TX, y, e0, nx);
    if (hx < 0) { y[0] = -y[0]; y[1] = -y[1]; return -n; }
    return n;
  }

  // ---------- jádra sin/cos/tan na [-pi/4, pi/4] ----------
  var S1 = -1.66666666666666324348e-01, /* 0xBFC55555, 0x55555549 */
    S2 = 8.33333333332248946124e-03,   /* 0x3F811111, 0x1110F8A6 */
    S3 = -1.98412698298579493134e-04,  /* 0xBF2A01A0, 0x19C161D5 */
    S4 = 2.75573137070700676789e-06,   /* 0x3EC71DE3, 0x57B1FE7D */
    S5 = -2.50507602534068634195e-08,  /* 0xBE5AE5E6, 0x8A2B9CEB */
    S6 = 1.58969099521155010221e-10;   /* 0x3DE5D93A, 0x5ACFD57C */
  function kSin(x, y, iy) {
    var z, r, v, ix = hi(x) & 0x7fffffff;
    if (ix < 0x3e400000) { if ((x | 0) === 0) return x; }
    z = x * x; v = z * x;
    r = S2 + z * (S3 + z * (S4 + z * (S5 + z * S6)));
    if (iy === 0) return x + v * (S1 + z * r);
    return x - ((z * (0.5 * y - v * r) - y) - v * S1);
  }
  var C1 = 4.16666666666666019037e-02, /* 0x3FA55555, 0x5555554C */
    C2 = -1.38888888888741095749e-03,  /* 0xBF56C16C, 0x16C15177 */
    C3 = 2.48015872894767294178e-05,   /* 0x3EFA01A0, 0x19CB1590 */
    C4 = -2.75573143513906633035e-07,  /* 0xBE927E4F, 0x809C52AD */
    C5 = 2.08757232129817482790e-09,   /* 0x3E21EE9E, 0xBDB4B1C4 */
    C6 = -1.13596475577881948265e-11;  /* 0xBDA8FAE9, 0xBE8838D4 */
  function kCos(x, y) {
    var a, hz, z, r, qx, ix = hi(x) & 0x7fffffff;
    if (ix < 0x3e400000) { if ((x | 0) === 0) return 1.0; }
    z = x * x;
    r = z * (C1 + z * (C2 + z * (C3 + z * (C4 + z * (C5 + z * C6)))));
    if (ix < 0x3FD33333) return 1.0 - (0.5 * z - (z * r - x * y));
    if (ix > 0x3fe90000) qx = 0.28125;
    else qx = mk(ix - 0x00200000, 0);
    hz = 0.5 * z - qx;
    a = 1.0 - qx;
    return a - (hz - (z * r - x * y));
  }
  var T = [
    3.33333333333334091986e-01,  /* 3FD55555, 55555563 */
    1.33333333333201242699e-01,  /* 3FC11111, 1110FE7A */
    5.39682539762260521377e-02,  /* 3FABA1BA, 1BB341FE */
    2.18694882948595424599e-02,  /* 3F9664F4, 8406D637 */
    8.86323982359930005737e-03,  /* 3F8226E3, E96E8493 */
    3.59207910759131235356e-03,  /* 3F6D6D22, C9560328 */
    1.45620945432529025516e-03,  /* 3F57DBC8, FEE08315 */
    5.88041240820264096874e-04,  /* 3F4344D8, F2F26501 */
    2.46463134818469906812e-04,  /* 3F3026F7, 1A8D1068 */
    7.81794442939557092300e-05,  /* 3F147E88, A03792A6 */
    7.14072491382608190305e-05,  /* 3F12B80F, 32F0A7E9 */
    -1.85586374855275456654e-05, /* BEF375CB, DB605373 */
    2.59073051863633712884e-05   /* 3EFB2A70, 74BF7AD4 */
  ];
  var pio4 = 7.85398163397448278999e-01, /* 3FE921FB, 54442D18 */
    pio4lo = 3.06161699786838301793e-17; /* 3C81A626, 33145C07 */
  function kTan(x, y, iy) {
    var z, r, v, w, s, a, t, ix, hx;
    hx = hi(x); ix = hx & 0x7fffffff;
    if (ix < 0x3e300000) {   // |x| < 2^-28
      if ((x | 0) === 0) {
        if (((ix | lo(x)) | (iy + 1)) === 0) return 1.0 / fabs(x);
        if (iy === 1) return x;
        w = x + y; z = setLo(w, 0);
        v = y - (z - x);
        a = -1.0 / w; t = setLo(a, 0);
        s = 1.0 + t * z;
        return t + a * (s + t * v);
      }
    }
    if (ix >= 0x3FE59428) {   // |x| >= 0.6744
      if (hx < 0) { x = -x; y = -y; }
      z = pio4 - x;
      w = pio4lo - y;
      x = z + w;
      y = 0.0;
    }
    z = x * x;
    w = z * z;
    r = T[1] + w * (T[3] + w * (T[5] + w * (T[7] + w * (T[9] + w * T[11]))));
    v = z * (T[2] + w * (T[4] + w * (T[6] + w * (T[8] + w * (T[10] + w * T[12])))));
    s = z * x;
    r = y + z * (s * (r + v) + y);
    r += T[0] * s;
    w = x + r;
    if (ix >= 0x3FE59428) {
      v = iy;
      return (1 - ((hx >> 30) & 2)) * (v - 2.0 * (x - (w * w / (w + v) - r)));
    }
    if (iy === 1) return w;
    z = setLo(w, 0);
    v = r - (z - x);
    a = -1.0 / w; t = setLo(a, 0);
    s = 1.0 + t * z;
    return t + a * (s + t * v);
  }
  function sin(x) {
    x = +x;
    var n, ix = hi(x) & 0x7fffffff;
    if (ix <= 0x3fe921fb) return kSin(x, 0.0, 0);
    if (ix >= 0x7ff00000) return x - x;
    n = remPio2(x, Y);
    switch (n & 3) {
      case 0: return kSin(Y[0], Y[1], 1);
      case 1: return kCos(Y[0], Y[1]);
      case 2: return -kSin(Y[0], Y[1], 1);
      default: return -kCos(Y[0], Y[1]);
    }
  }
  function cos(x) {
    x = +x;
    var n, ix = hi(x) & 0x7fffffff;
    if (ix <= 0x3fe921fb) return kCos(x, 0.0);
    if (ix >= 0x7ff00000) return x - x;
    n = remPio2(x, Y);
    switch (n & 3) {
      case 0: return kCos(Y[0], Y[1]);
      case 1: return -kSin(Y[0], Y[1], 1);
      case 2: return -kCos(Y[0], Y[1]);
      default: return kSin(Y[0], Y[1], 1);
    }
  }
  function tan(x) {
    x = +x;
    var n, ix = hi(x) & 0x7fffffff;
    if (ix <= 0x3fe921fb) return kTan(x, 0.0, 1);
    if (ix >= 0x7ff00000) return x - x;
    n = remPio2(x, Y);
    return kTan(Y[0], Y[1], 1 - ((n & 1) << 1));
  }

  // ---------- atan, atan2 ----------
  var atanhi = [
    4.63647609000806093515e-01, /* atan(0.5)hi 0x3FDDAC67, 0x0561BB4F */
    7.85398163397448278999e-01, /* atan(1.0)hi 0x3FE921FB, 0x54442D18 */
    9.82793723247329054082e-01, /* atan(1.5)hi 0x3FEF730B, 0xD281F69B */
    1.57079632679489655800e+00  /* atan(inf)hi 0x3FF921FB, 0x54442D18 */
  ];
  var atanlo = [
    2.26987774529616870924e-17, /* atan(0.5)lo 0x3C7A2B7F, 0x222F65E2 */
    3.06161699786838301793e-17, /* atan(1.0)lo 0x3C81A626, 0x33145C07 */
    1.39033110312309984516e-17, /* atan(1.5)lo 0x3C700788, 0x7AF0CBBD */
    6.12323399573676603587e-17  /* atan(inf)lo 0x3C91A626, 0x33145C07 */
  ];
  var aT = [
    3.33333333333329318027e-01,  /* 0x3FD55555, 0x5555550D */
    -1.99999999998764832476e-01, /* 0xBFC99999, 0x9998EBC4 */
    1.42857142725034663711e-01,  /* 0x3FC24924, 0x920083FF */
    -1.11111104054623557880e-01, /* 0xBFBC71C6, 0xFE231671 */
    9.09088713343650656196e-02,  /* 0x3FB745CD, 0xC54C206E */
    -7.69187620504482999495e-02, /* 0xBFB3B0F2, 0xAF749A6D */
    6.66107313738753120669e-02,  /* 0x3FB10D66, 0xA0D03D51 */
    -5.83357013379057348645e-02, /* 0xBFADDE2D, 0x52DEFD9A */
    4.97687799461593236017e-02,  /* 0x3FA97B4B, 0x24760DEB */
    -3.65315727442169155270e-02, /* 0xBFA2B444, 0x2C6A6C2F */
    1.62858201153657823623e-02   /* 0x3F90AD3A, 0xE322DA11 */
  ];
  function atan(x) {
    x = +x;
    var w, s1, s2, z, ix, hx, id;
    hx = hi(x); ix = hx & 0x7fffffff;
    if (ix >= 0x44100000) {   // |x| >= 2^66
      if (x !== x) return x + x;
      if (hx > 0) return atanhi[3] + atanlo[3];
      return -atanhi[3] - atanlo[3];
    }
    if (ix < 0x3fdc0000) {   // |x| < 0.4375
      if (ix < 0x3e400000) return x;   // |x| < 2^-27
      id = -1;
    } else {
      x = fabs(x);
      if (ix < 0x3ff30000) {   // |x| < 1.1875
        if (ix < 0x3fe60000) { id = 0; x = (2.0 * x - 1.0) / (2.0 + x); }
        else { id = 1; x = (x - 1.0) / (x + 1.0); }
      } else if (ix < 0x40038000) { id = 2; x = (x - 1.5) / (1.0 + 1.5 * x); }
      else { id = 3; x = -1.0 / x; }
    }
    z = x * x; w = z * z;
    s1 = z * (aT[0] + w * (aT[2] + w * (aT[4] + w * (aT[6] + w * (aT[8] + w * aT[10])))));
    s2 = w * (aT[1] + w * (aT[3] + w * (aT[5] + w * (aT[7] + w * aT[9]))));
    if (id < 0) return x - x * (s1 + s2);
    z = atanhi[id] - ((x * (s1 + s2) - atanlo[id]) - x);
    return (hx < 0) ? -z : z;
  }
  var pi_o_4 = 7.8539816339744827900E-01, /* 0x3FE921FB, 0x54442D18 */
    pi_o_2 = 1.5707963267948965580E+00,   /* 0x3FF921FB, 0x54442D18 */
    pi = 3.1415926535897931160E+00,       /* 0x400921FB, 0x54442D18 */
    pi_lo = 1.2246467991473531772E-16;    /* 0x3CA1A626, 0x33145C07 */
  function atan2(y, x) {
    y = +y; x = +x;
    var z, k, m, hx, hy, ix, iy, lx, ly;
    if (x !== x || y !== y) return x + y;
    hx = hi(x); ix = hx & 0x7fffffff; lx = lo(x);
    hy = hi(y); iy = hy & 0x7fffffff; ly = lo(y);
    if (x === 1.0) return atan(y);
    m = ((hy >>> 31) & 1) | ((hx >>> 30) & 2);   // 2*znaménko(x)+znaménko(y)
    if ((iy | ly) === 0) {   // y = +-0
      if (m < 2) return y;
      return m === 2 ? pi + tiny : -pi - tiny;
    }
    if ((ix | lx) === 0) return (hy < 0) ? -pi_o_2 - tiny : pi_o_2 + tiny;
    if (ix === 0x7ff00000) {
      if (iy === 0x7ff00000) {
        switch (m) { case 0: return pi_o_4 + tiny; case 1: return -pi_o_4 - tiny; case 2: return 3.0 * pi_o_4 + tiny; default: return -3.0 * pi_o_4 - tiny; }
      }
      switch (m) { case 0: return 0.0; case 1: return -0.0; case 2: return pi + tiny; default: return -pi - tiny; }
    }
    if (iy === 0x7ff00000) return (hy < 0) ? -pi_o_2 - tiny : pi_o_2 + tiny;
    k = (iy - ix) >> 20;
    if (k > 60) { z = pi_o_2 + 0.5 * pi_lo; m &= 1; }   // |y/x| > 2^60
    else if (hx < 0 && k < -60) z = 0.0;                 // 0 > |y|/x > -2^-60
    else z = atan(fabs(y / x));
    switch (m) {
      case 0: return z;
      case 1: return -z;
      case 2: return pi - (z - pi_lo);
      default: return (z - pi_lo) - pi;
    }
  }

  // ---------- asin, acos ----------
  var pio2_hi = 1.57079632679489655800e+00, /* 0x3FF921FB, 0x54442D18 */
    pio2_lo = 6.12323399573676603587e-17,   /* 0x3C91A626, 0x33145C07 */
    pio4_hi = 7.85398163397448278999e-01,   /* 0x3FE921FB, 0x54442D18 */
    pS0 = 1.66666666666666657415e-01,  /* 0x3FC55555, 0x55555555 */
    pS1 = -3.25565818622400915405e-01, /* 0xBFD4D612, 0x03EB6F7D */
    pS2 = 2.01212532134862925881e-01,  /* 0x3FC9C155, 0x0E884455 */
    pS3 = -4.00555345006794114027e-02, /* 0xBFA48228, 0xB5688F3B */
    pS4 = 7.91534994289814532176e-04,  /* 0x3F49EFE0, 0x7501B288 */
    pS5 = 3.47933107596021167570e-05,  /* 0x3F023DE1, 0x0DFDF709 */
    qS1 = -2.40339491173441421878e+00, /* 0xC0033A27, 0x1C8A2D4B */
    qS2 = 2.02094576023350569471e+00,  /* 0x40002AE5, 0x9C598AC8 */
    qS3 = -6.88283971605453293030e-01, /* 0xBFE6066C, 0x1B8D0159 */
    qS4 = 7.70381505559019352791e-02;  /* 0x3FB3B8C5, 0xB12E9282 */
  function asin(x) {
    x = +x;
    var t, w, p, q, c, r, s, hx, ix;
    hx = hi(x); ix = hx & 0x7fffffff;
    if (ix >= 0x3ff00000) {   // |x| >= 1
      if (((ix - 0x3ff00000) | lo(x)) === 0) return x * pio2_hi + x * pio2_lo;
      return (x - x) / (x - x);
    } else if (ix < 0x3fe00000) {   // |x| < 0.5
      if (ix < 0x3e400000) return x;
      t = x * x;
      p = t * (pS0 + t * (pS1 + t * (pS2 + t * (pS3 + t * (pS4 + t * pS5)))));
      q = 1.0 + t * (qS1 + t * (qS2 + t * (qS3 + t * qS4)));
      w = p / q;
      return x + x * w;
    }
    w = 1.0 - fabs(x);
    t = w * 0.5;
    p = t * (pS0 + t * (pS1 + t * (pS2 + t * (pS3 + t * (pS4 + t * pS5)))));
    q = 1.0 + t * (qS1 + t * (qS2 + t * (qS3 + t * qS4)));
    s = sqrt(t);
    if (ix >= 0x3FEF3333) {   // |x| > 0.975
      w = p / q;
      t = pio2_hi - (2.0 * (s + s * w) - pio2_lo);
    } else {
      w = setLo(s, 0);
      c = (t - w * w) / (s + w);
      r = p / q;
      p = 2.0 * s * r - (pio2_lo - 2.0 * c);
      q = pio4_hi - 2.0 * w;
      t = pio4_hi - (p - q);
    }
    return hx > 0 ? t : -t;
  }
  function acos(x) {
    x = +x;
    var z, p, q, r, w, s, c, df, hx, ix;
    hx = hi(x); ix = hx & 0x7fffffff;
    if (ix >= 0x3ff00000) {   // |x| >= 1
      if (((ix - 0x3ff00000) | lo(x)) === 0) return hx > 0 ? 0.0 : pi + 2.0 * pio2_lo;
      return (x - x) / (x - x);
    }
    if (ix < 0x3fe00000) {   // |x| < 0.5
      if (ix <= 0x3c600000) return pio2_hi + pio2_lo;
      z = x * x;
      p = z * (pS0 + z * (pS1 + z * (pS2 + z * (pS3 + z * (pS4 + z * pS5)))));
      q = 1.0 + z * (qS1 + z * (qS2 + z * (qS3 + z * qS4)));
      r = p / q;
      return pio2_hi - (x - (pio2_lo - x * r));
    } else if (hx < 0) {   // x < -0.5
      z = (1.0 + x) * 0.5;
      p = z * (pS0 + z * (pS1 + z * (pS2 + z * (pS3 + z * (pS4 + z * pS5)))));
      q = 1.0 + z * (qS1 + z * (qS2 + z * (qS3 + z * qS4)));
      s = sqrt(z);
      r = p / q;
      w = r * s - pio2_lo;
      return pi - 2.0 * (s + w);
    }
    z = (1.0 - x) * 0.5;   // x > 0.5
    s = sqrt(z);
    df = setLo(s, 0);
    c = (z - df * df) / (s + df);
    p = z * (pS0 + z * (pS1 + z * (pS2 + z * (pS3 + z * (pS4 + z * pS5)))));
    q = 1.0 + z * (qS1 + z * (qS2 + z * (qS3 + z * qS4)));
    r = p / q;
    w = r * s + c;
    return 2.0 * (df + w);
  }

  // ---------- exp, expm1 ----------
  var o_threshold = 7.09782712893383973096e+02, /* 0x40862E42, 0xFEFA39EF */
    u_threshold = -7.45133219101941108420e+02,  /* 0xc0874910, 0xD52D3051 */
    ln2HI = 6.93147180369123816490e-01,         /* 0x3fe62e42, 0xfee00000 */
    ln2LO = 1.90821492927058770002e-10,         /* 0x3dea39ef, 0x35793c76 */
    invln2 = 1.44269504088896338700e+00,        /* 0x3ff71547, 0x652b82fe */
    P1 = 1.66666666666666019037e-01,  /* 0x3FC55555, 0x5555553E */
    P2 = -2.77777777770155933842e-03, /* 0xBF66C16C, 0x16BEBD93 */
    P3 = 6.61375632143793436117e-05,  /* 0x3F11566A, 0xAF25DE2C */
    P4 = -1.65339022054652515390e-06, /* 0xBEBBBD41, 0xC5D26BF1 */
    P5 = 4.13813679705723846039e-08,  /* 0x3E663769, 0x72BEA4D0 */
    twom1000 = 9.33263618503218878990e-302; /* 2^-1000 = 0x01700000, 0 */
  function exp(x) {
    x = +x;
    var y, hi_, lo_ = 0, c, t, k = 0, xsb, hx;
    hx = hi(x);
    xsb = (hx >>> 31) & 1;
    hx &= 0x7fffffff;
    if (hx >= 0x40862E42) {   // |x| >= 709.78
      if (hx >= 0x7ff00000) {
        if (x !== x) return x + x;
        return xsb === 0 ? x : 0.0;
      }
      if (x > o_threshold) return huge * huge;
      if (x < u_threshold) return twom1000 * twom1000;
    }
    if (hx > 0x3fd62e42) {   // |x| > 0.5 ln2
      if (hx < 0x3FF0A2B2) {   // |x| < 1.5 ln2
        if (xsb === 0) { hi_ = x - ln2HI; lo_ = ln2LO; k = 1; }
        else { hi_ = x + ln2HI; lo_ = -ln2LO; k = -1; }
      } else {
        k = (invln2 * x + (xsb === 0 ? 0.5 : -0.5)) | 0;
        t = k;
        hi_ = x - t * ln2HI;
        lo_ = t * ln2LO;
      }
      x = hi_ - lo_;
    } else if (hx < 0x3e300000) {   // |x| < 2^-28
      return 1.0 + x;
    } else k = 0;
    t = x * x;
    c = x - t * (P1 + t * (P2 + t * (P3 + t * (P4 + t * P5))));
    if (k === 0) return 1.0 - ((x * c) / (c - 2.0) - x);
    y = 1.0 - ((lo_ - (x * c) / (2.0 - c)) - hi_);
    if (k >= -1021) {
      if (k === 1024) return y * 2.0 * P2_1023;
      return y * mk((0x3ff + k) << 20, 0);
    }
    return y * mk((0x3ff + k + 1000) << 20, 0) * twom1000;
  }
  var Q1 = -3.33333333333331316428e-02, /* BFA11111 111110F4 */
    Q2 = 1.58730158725481460165e-03,    /* 3F5A01A0 19FE5585 */
    Q3 = -7.93650757867487942473e-05,   /* BF14CE19 9EAADBB7 */
    Q4 = 4.00821782732936239552e-06,    /* 3ED0CFCA 86E65239 */
    Q5 = -2.01099218183624371326e-07;   /* BE8AFDB7 6E09C32D */
  function expm1(x) {
    var y, hi_, lo_, c = 0, t, e, hxs, hfx, r1, k, xsb, hx;
    hx = hi(x);
    xsb = hx & 0x80000000;
    hx &= 0x7fffffff;
    if (hx >= 0x4043687A) {   // |x| >= 56*ln2
      if (hx >= 0x40862E42) {   // |x| >= 709.78
        if (hx >= 0x7ff00000) {
          if (x !== x) return x + x;
          return xsb === 0 ? x : -1.0;
        }
        if (x > o_threshold) return huge * huge;
      }
      if (xsb !== 0) return tiny - 1.0;   // x < -56*ln2
    }
    if (hx > 0x3fd62e42) {   // |x| > 0.5 ln2
      if (hx < 0x3FF0A2B2) {
        if (xsb === 0) { hi_ = x - ln2HI; lo_ = ln2LO; k = 1; }
        else { hi_ = x + ln2HI; lo_ = -ln2LO; k = -1; }
      } else {
        k = (invln2 * x + (xsb === 0 ? 0.5 : -0.5)) | 0;
        t = k;
        hi_ = x - t * ln2HI;
        lo_ = t * ln2LO;
      }
      x = hi_ - lo_;
      c = (hi_ - x) - lo_;
    } else if (hx < 0x3c900000) {   // |x| < 2^-54
      return x;
    } else k = 0;
    hfx = 0.5 * x;
    hxs = x * hfx;
    r1 = 1.0 + hxs * (Q1 + hxs * (Q2 + hxs * (Q3 + hxs * (Q4 + hxs * Q5))));
    t = 3.0 - r1 * hfx;
    e = hxs * ((r1 - t) / (6.0 - x * t));
    if (k === 0) return x - (x * e - hxs);
    e = (x * (e - c) - c);
    e -= hxs;
    if (k === -1) return 0.5 * (x - e) - 0.5;
    if (k === 1) {
      if (x < -0.25) return -2.0 * (e - (x + 0.5));
      return 1.0 + 2.0 * (x - e);
    }
    if (k <= -2 || k > 56) {
      y = 1.0 - (e - x);
      if (k === 1024) y = y * 2.0 * P2_1023;
      else y = y * scalbn(1.0, k);
      return y - 1.0;
    }
    if (k < 20) {
      t = mk(0x3ff00000 - (0x200000 >> k), 0);   // 1-2^-k
      y = t - (e - x);
      y = setHi(y, hi(y) + (k << 20));
    } else {
      t = mk((0x3ff - k) << 20, 0);   // 2^-k
      y = x - (e + t);
      y += 1.0;
      y = setHi(y, hi(y) + (k << 20));
    }
    return y;
  }

  // ---------- log, log2, log10 ----------
  var two54 = 1.80143985094819840000e+16, /* 43500000 00000000 */
    Lg1 = 6.666666666666735130e-01, /* 3FE55555 55555593 */
    Lg2 = 3.999999999940941908e-01, /* 3FD99999 9997FA04 */
    Lg3 = 2.857142874366239149e-01, /* 3FD24924 94229359 */
    Lg4 = 2.222219843214978396e-01, /* 3FCC71C5 1D8E78AF */
    Lg5 = 1.818357216161805012e-01, /* 3FC74664 96CB03DE */
    Lg6 = 1.531383769920937332e-01, /* 3FC39A09 D078C69F */
    Lg7 = 1.479819860511658591e-01; /* 3FC2F112 DF3E5244 */
  function log(x) {
    x = +x;
    var hfsq, f, s, z, R, w, t1, t2, dk, k, hx, i, j, lx;
    hx = hi(x); lx = lo(x);
    k = 0;
    if (hx < 0x00100000) {   // x < 2^-1022
      if (((hx & 0x7fffffff) | lx) === 0) return -Infinity;
      if (hx < 0) return NaN;
      k -= 54; x *= two54;
      hx = hi(x);
    }
    if (hx >= 0x7ff00000) return x + x;
    k += (hx >> 20) - 1023;
    hx &= 0x000fffff;
    i = (hx + 0x95f64) & 0x100000;
    x = setHi(x, hx | (i ^ 0x3ff00000));
    k += (i >> 20);
    f = x - 1.0;
    if ((0x000fffff & (2 + hx)) < 3) {   // |f| < 2^-20
      if (f === 0.0) { if (k === 0) return 0.0; dk = k; return dk * ln2HI + dk * ln2LO; }
      R = f * f * (0.5 - 0.33333333333333333 * f);
      if (k === 0) return f - R;
      dk = k; return dk * ln2HI - ((R - dk * ln2LO) - f);
    }
    s = f / (2.0 + f);
    dk = k;
    z = s * s;
    i = hx - 0x6147a;
    w = z * z;
    j = 0x6b851 - hx;
    t1 = w * (Lg2 + w * (Lg4 + w * Lg6));
    t2 = z * (Lg1 + w * (Lg3 + w * (Lg5 + w * Lg7)));
    i |= j;
    R = t2 + t1;
    if (i > 0) {
      hfsq = 0.5 * f * f;
      if (k === 0) return f - (hfsq - s * (hfsq + R));
      return dk * ln2HI - ((hfsq - (s * (hfsq + R) + dk * ln2LO)) - f);
    }
    if (k === 0) return f - s * (f - R);
    return dk * ln2HI - ((s * (f - R) - dk * ln2LO) - f);
  }
  function kLog1p(f) {
    var hfsq, s, z, R, w, t1, t2;
    s = f / (2.0 + f);
    z = s * s;
    w = z * z;
    t1 = w * (Lg2 + w * (Lg4 + w * Lg6));
    t2 = z * (Lg1 + w * (Lg3 + w * (Lg5 + w * Lg7)));
    R = t2 + t1;
    hfsq = 0.5 * f * f;
    return s * (hfsq + R);
  }
  // společná normalizace pro log2/log10: vrací k (exponent) a do LN.f podíl f = x' - 1 (x' v [sqrt(2)/2, sqrt(2)))
  var LN = { f: 0, special: 0, v: 0 };
  function logPrep(x) {
    var k = 0, hx = hi(x), lx = lo(x), i;
    LN.special = 0;
    if (hx < 0x00100000) {
      if (((hx & 0x7fffffff) | lx) === 0) { LN.special = 1; LN.v = -Infinity; return 0; }
      if (hx < 0) { LN.special = 1; LN.v = NaN; return 0; }
      k -= 54; x *= two54; hx = hi(x);
    }
    if (hx >= 0x7ff00000) { LN.special = 1; LN.v = x + x; return 0; }
    if (hx === 0x3ff00000 && lo(x) === 0) { LN.special = 1; LN.v = 0.0; return 0; }
    k += (hx >> 20) - 1023;
    hx &= 0x000fffff;
    i = (hx + 0x95f64) & 0x100000;
    x = setHi(x, hx | (i ^ 0x3ff00000));
    k += (i >> 20);
    LN.f = x - 1.0;
    return k;
  }
  var ivln2hi = 1.44269504072144627571e+00, /* 0x3ff71547, 0x65200000 */
    ivln2lo = 1.67517131648865118353e-10;   /* 0x3de705fc, 0x2eefa200 */
  function log2(x) {
    x = +x;
    var f, hfsq, hi_, lo_, r, valHi, valLo, w, y;
    var k = logPrep(x);
    if (LN.special) return LN.v;
    y = k; f = LN.f;
    hfsq = 0.5 * f * f;
    r = kLog1p(f);
    hi_ = setLo(f - hfsq, 0);
    lo_ = (f - hi_) - hfsq + r;
    valHi = hi_ * ivln2hi;
    valLo = (lo_ + hi_) * ivln2lo + lo_ * ivln2hi;
    w = y + valHi;
    valLo += (y - w) + valHi;
    valHi = w;
    return valLo + valHi;
  }
  var ivln10hi = 4.34294481878168880939e-01, /* 0x3fdbcb7b, 0x15200000 */
    ivln10lo = 2.50829467116452752298e-11,   /* 0x3dbb9438, 0xca9aadd5 */
    log10_2hi = 3.01029995663611771306e-01,  /* 0x3FD34413, 0x509F6000 */
    log10_2lo = 3.69423907715893078616e-13;  /* 0x3D59FEF3, 0x11F12B36 */
  function log10(x) {
    x = +x;
    var f, hfsq, hi_, lo_, r, valHi, valLo, w, y, y2;
    var k = logPrep(x);
    if (LN.special) return LN.v;
    y = k; f = LN.f;
    hfsq = 0.5 * f * f;
    r = kLog1p(f);
    hi_ = setLo(f - hfsq, 0);
    lo_ = (f - hi_) - hfsq + r;
    valHi = hi_ * ivln10hi;
    y2 = y * log10_2hi;
    valLo = y * log10_2lo + (lo_ + hi_) * ivln10lo + lo_ * ivln10hi;
    w = y2 + valHi;
    valLo += (y2 - w) + valHi;
    valHi = w;
    return valLo + valHi;
  }

  // ---------- pow ----------
  var bp = [1.0, 1.5],
    dp_h = [0.0, 5.84962487220764160156e-01], /* 0x3FE2B803, 0x40000000 */
    dp_l = [0.0, 1.35003920212974897128e-08], /* 0x3E4CFDEB, 0x43CFD006 */
    two53 = 9007199254740992.0,
    L1 = 5.99999999999994648725e-01, /* 0x3FE33333, 0x33333303 */
    L2 = 4.28571428578550184252e-01, /* 0x3FDB6DB6, 0xDB6FABFF */
    L3 = 3.33333329818377432918e-01, /* 0x3FD55555, 0x518F264D */
    L4 = 2.72728123808534006489e-01, /* 0x3FD17460, 0xA91D4101 */
    L5 = 2.30660745775561754067e-01, /* 0x3FCD864A, 0x93C9DB65 */
    L6 = 2.06975017800338417784e-01, /* 0x3FCA7E28, 0x4A454EEF */
    lg2 = 6.93147180559945286227e-01,   /* 0x3FE62E42, 0xFEFA39EF */
    lg2_h = 6.93147182464599609375e-01, /* 0x3FE62E43, 0x00000000 */
    lg2_l = -1.90465429995776804525e-09, /* 0xBE205C61, 0x0CA86C39 */
    ovt = 8.0085662595372944372e-17,
    cp = 9.61796693925975554329e-01,   /* 0x3FEEC709, 0xDC3A03FD */
    cp_h = 9.61796700954437255859e-01, /* 0x3FEEC709, 0xE0000000 */
    cp_l = -7.02846165095275826516e-09, /* 0xBE3E2FE0, 0x145B01F5 */
    ivln2 = 1.44269504088896338700e+00,   /* 0x3FF71547, 0x652B82FE */
    ivln2_h = 1.44269502162933349609e+00, /* 0x3FF71547, 0x60000000 */
    ivln2_l = 1.92596299112661746887e-08; /* 0x3E54AE0B, 0xF85DDF44 */
  function pow(x, y) {
    x = +x; y = +y;
    var z, ax, z_h, z_l, p_h, p_l, y1, t1, t2, r, s, t, u, v, w;
    var i, j, k, yisint, n, hx, hy, ix, iy, lx, ly;
    var ss, s2, s_h, s_l, t_h, t_l;
    hx = hi(x); lx = lo(x);
    hy = hi(y); ly = lo(y);
    ix = hx & 0x7fffffff; iy = hy & 0x7fffffff;
    if ((iy | ly) === 0) return 1.0;   // x^0 = 1 (i pro NaN)
    if (x !== x || y !== y) return NaN;
    // je y celé číslo (pro x < 0)? 0 = ne, 1 = liché, 2 = sudé
    yisint = 0;
    if (hx < 0) {
      if (iy >= 0x43400000) yisint = 2;
      else if (iy >= 0x3ff00000) {
        k = (iy >> 20) - 0x3ff;
        if (k > 20) {
          j = ly >>> (52 - k);
          if (((j << (52 - k)) >>> 0) === ly) yisint = 2 - (j & 1);
        } else if (ly === 0) {
          j = iy >> (20 - k);
          if ((j << (20 - k)) === iy) yisint = 2 - (j & 1);
        }
      }
    }
    if (ly === 0) {
      if (iy === 0x7ff00000) {   // y = +-inf
        if (((ix - 0x3ff00000) | lx) === 0) return NaN;   // (+-1)^+-inf = NaN (JS)
        if (ix >= 0x3ff00000) return hy >= 0 ? y : 0.0;
        return hy < 0 ? -y : 0.0;
      }
      if (iy === 0x3ff00000) return hy < 0 ? 1.0 / x : x;   // y = +-1
      if (hy === 0x40000000) return x * x;   // y = 2
      if (hy === 0x3fe00000 && hx >= 0) return sqrt(x);   // y = 0.5, x >= +0
    }
    ax = fabs(x);
    if (lx === 0) {
      if (ix === 0x7ff00000 || ix === 0 || ix === 0x3ff00000) {   // x = +-0, +-inf, +-1
        z = ax;
        if (hy < 0) z = 1.0 / z;
        if (hx < 0) {
          if (((ix - 0x3ff00000) | yisint) === 0) z = NaN;   // (-1)^neceločíselné
          else if (yisint === 1) z = -z;
        }
        return z;
      }
    }
    n = (hx >>> 31) - 1;
    if ((n | yisint) === 0) return NaN;   // (x<0)^neceločíselné
    s = 1.0;
    if ((n | (yisint - 1)) === 0) s = -1.0;   // záporné^liché
    if (iy > 0x41e00000) {   // |y| > 2^31
      if (iy > 0x43f00000) {   // |y| > 2^64
        if (ix <= 0x3fefffff) return hy < 0 ? huge * huge : tiny * tiny;
        if (ix >= 0x3ff00000) return hy > 0 ? huge * huge : tiny * tiny;
      }
      if (ix < 0x3fefffff) return hy < 0 ? s * huge * huge : s * tiny * tiny;
      if (ix > 0x3ff00000) return hy > 0 ? s * huge * huge : s * tiny * tiny;
      t = ax - 1.0;
      w = (t * t) * (0.5 - t * (0.3333333333333333333333 - t * 0.25));
      u = ivln2_h * t;
      v = t * ivln2_l - w * ivln2;
      t1 = setLo(u + v, 0);
      t2 = v - (t1 - u);
    } else {
      n = 0;
      if (ix < 0x00100000) { ax *= two53; n -= 53; ix = hi(ax); }   // subnormální
      n += (ix >> 20) - 0x3ff;
      j = ix & 0x000fffff;
      ix = j | 0x3ff00000;
      if (j <= 0x3988E) k = 0;
      else if (j < 0xBB67A) k = 1;
      else { k = 0; n += 1; ix -= 0x00100000; }
      ax = setHi(ax, ix);
      u = ax - bp[k];
      v = 1.0 / (ax + bp[k]);
      ss = u * v;
      s_h = setLo(ss, 0);
      t_h = mk(((ix >> 1) | 0x20000000) + 0x00080000 + (k << 18), 0);
      t_l = ax - (t_h - bp[k]);
      s_l = v * ((u - s_h * t_h) - s_h * t_l);
      s2 = ss * ss;
      r = s2 * s2 * (L1 + s2 * (L2 + s2 * (L3 + s2 * (L4 + s2 * (L5 + s2 * L6)))));
      r += s_l * (s_h + ss);
      s2 = s_h * s_h;
      t_h = setLo(3.0 + s2 + r, 0);
      t_l = r - ((t_h - 3.0) - s2);
      u = s_h * t_h;
      v = s_l * t_h + t_l * ss;
      p_h = setLo(u + v, 0);
      p_l = v - (p_h - u);
      z_h = cp_h * p_h;
      z_l = cp_l * p_h + p_l * cp + dp_l[k];
      t = n;
      t1 = setLo(((z_h + z_l) + dp_h[k]) + t, 0);
      t2 = z_l - (((t1 - t) - dp_h[k]) - z_h);
    }
    y1 = setLo(y, 0);
    p_l = (y - y1) * t1 + y * t2;
    p_h = y1 * t1;
    z = p_l + p_h;
    j = hi(z);
    i = lo(z) | 0;
    if (j >= 0x40900000) {   // z >= 1024
      if (((j - 0x40900000) | i) !== 0) return s * huge * huge;
      if (p_l + ovt > z - p_h) return s * huge * huge;
    } else if ((j & 0x7fffffff) >= 0x4090cc00) {   // z <= -1075
      if (j !== (0xc090cc00 | 0) || i !== 0) return s * tiny * tiny;
      if (p_l <= z - p_h) return s * tiny * tiny;
    }
    // 2^(p_h+p_l)
    i = j & 0x7fffffff;
    k = (i >> 20) - 0x3ff;
    n = 0;
    if (i > 0x3fe00000) {   // |z| > 0.5
      n = j + (0x00100000 >> (k + 1));
      k = ((n & 0x7fffffff) >> 20) - 0x3ff;
      t = mk(n & ~(0x000fffff >> k), 0);
      n = ((n & 0x000fffff) | 0x00100000) >> (20 - k);
      if (j < 0) n = -n;
      p_h -= t;
    }
    t = setLo(p_l + p_h, 0);
    u = t * lg2_h;
    v = (p_l - (t - p_h)) * lg2 + t * lg2_l;
    z = u + v;
    w = v - (z - u);
    t = z * z;
    t1 = z - t * (P1 + t * (P2 + t * (P3 + t * (P4 + t * P5))));
    r = (z * t1) / (t1 - 2.0) - (w + z * w);
    z = 1.0 - (r - z);
    j = hi(z);
    j += (n << 20);
    if ((j >> 20) <= 0) z = scalbn(z, n);   // subnormální výsledek
    else z = setHi(z, j);
    return s * z;
  }

  // ---------- cbrt, sinh, cosh, tanh, hypot ----------
  var B1 = 715094163, B2 = 696219795,
    CB_C = 5.42857142857142815906e-01,  /* 19/35 0x3FE15F15, 0xF15F15F1 */
    CB_D = -7.05306122448979611050e-01, /* -864/1225 0xBFE691DE, 0x2532C834 */
    CB_E = 1.41428571428571436819e+00,  /* 99/70 0x3FF6A0EA, 0x0EA0EA0F */
    CB_F = 1.60714285714285720630e+00,  /* 45/28 0x3FF9B6DB, 0x6DB6DB6E */
    CB_G = 3.57142857142857150787e-01;  /* 5/14 0x3FD6DB6D, 0xB6DB6DB7 */
  function cbrt(x) {
    x = +x;
    var hx, r, s, t, w, sign;
    hx = hi(x);
    sign = hx & 0x80000000;
    hx = (hx ^ sign) | 0;
    if (hx >= 0x7ff00000) return x + x;
    if ((hx | lo(x)) === 0) return x;
    x = setHi(x, hx);   // |x|
    if (hx < 0x00100000) {   // subnormální
      t = mk(0x43500000, 0) * x;
      t = setHi(t, ((hi(t) / 3) | 0) + B2);
    } else t = mk(((hx / 3) | 0) + B1, 0);
    r = t * t / x;
    s = CB_C + r * t;
    t *= CB_G + CB_F / (s + CB_E + CB_D / s);
    t = mk(hi(t) + 1, 0);
    s = t * t;
    r = x / s;
    w = t + t;
    r = (r - t) / (w + r);
    t = t + t * r;
    return sign ? -t : t;
  }
  function sinh(x) {
    x = +x;
    var t, w, h, ix, jx, lx;
    jx = hi(x); ix = jx & 0x7fffffff;
    if (ix >= 0x7ff00000) return x + x;
    h = jx < 0 ? -0.5 : 0.5;
    if (ix < 0x40360000) {   // |x| < 22
      if (ix < 0x3e300000) return x;
      t = expm1(fabs(x));
      if (ix < 0x3ff00000) return h * (2.0 * t - t * t / (t + 1.0));
      return h * (t + t / (t + 1.0));
    }
    if (ix < 0x40862E42) return h * exp(fabs(x));
    lx = lo(x);
    if (ix < 0x408633CE || (ix === 0x408633ce && lx <= 0x8fb9f87d)) {
      w = exp(0.5 * fabs(x));
      t = h * w;
      return t * w;
    }
    return x * 1.0e307;
  }
  function cosh(x) {
    x = +x;
    var t, w, ix, lx;
    ix = hi(x) & 0x7fffffff;
    if (ix >= 0x7ff00000) return x * x;
    if (ix < 0x3fd62e43) {   // |x| < 0.5*ln2
      t = expm1(fabs(x));
      w = 1.0 + t;
      if (ix < 0x3c800000) return w;
      return 1.0 + (t * t) / (w + w);
    }
    if (ix < 0x40360000) { t = exp(fabs(x)); return 0.5 * t + 0.5 / t; }
    if (ix < 0x40862E42) return 0.5 * exp(fabs(x));
    lx = lo(x);
    if (ix < 0x408633CE || (ix === 0x408633ce && lx <= 0x8fb9f87d)) {
      w = exp(0.5 * fabs(x));
      t = 0.5 * w;
      return t * w;
    }
    return huge * huge;
  }
  function tanh(x) {
    x = +x;
    var t, z, jx, ix;
    jx = hi(x); ix = jx & 0x7fffffff;
    if (ix >= 0x7ff00000) return jx >= 0 ? 1.0 / x + 1.0 : 1.0 / x - 1.0;
    if (ix < 0x40360000) {   // |x| < 22
      if (ix < 0x3c800000) return x * (1.0 + x);
      if (ix >= 0x3ff00000) { t = expm1(2.0 * fabs(x)); z = 1.0 - 2.0 / (t + 2.0); }
      else { t = expm1(-2.0 * fabs(x)); z = -t / (t + 2.0); }
    } else z = 1.0 - tiny;
    return jx >= 0 ? z : -z;
  }
  // hypot: stejný postup jako V8 (škálování největší hodnotou, Kahanův součet čtverců); jen aritmetika a sqrt
  var HYA = [];
  function hypot(a, b) {
    var n = arguments.length, i, m = 0, nan = false, v, sum = 0, comp = 0, sm, pre;
    if (n === 2) {
      a = fabs(+a); b = fabs(+b);
      if (a === Infinity || b === Infinity) return Infinity;
      if (a !== a || b !== b) return NaN;
      m = a > b ? a : b;
      if (m === 0) return 0;
      a /= m; b /= m;
      return sqrt(a * a + b * b) * m;
    }
    HYA.length = n;
    for (i = 0; i < n; i++) { v = fabs(+arguments[i]); HYA[i] = v; if (v === Infinity) m = Infinity; else if (v !== v) nan = true; else if (v > m) m = v; }
    for (i = 0; i < n; i++) if (HYA[i] === Infinity) return Infinity;
    if (nan) return NaN;
    if (m === 0) return 0;
    for (i = 0; i < n; i++) { v = HYA[i] / m; sm = v * v - comp; pre = sum + sm; comp = (pre - sum) - sm; sum = pre; }
    return sqrt(sum) * m;
  }

  var FN = { sin: sin, cos: cos, tan: tan, atan: atan, atan2: atan2, asin: asin, acos: acos, exp: exp, log: log, pow: pow,
    hypot: hypot, cbrt: cbrt, log2: log2, log10: log10, sinh: sinh, cosh: cosh, tanh: tanh };
  var NATIVE = {}, on = false;
  Object.keys(FN).forEach(function (k) { NATIVE[k] = Math[k]; });
  window.PPMATH = {
    fn: FN,
    native: NATIVE,
    expm1: expm1,
    get on() { return on; },
    install: function () { if (on) return; on = true; Object.keys(FN).forEach(function (k) { Math[k] = FN[k]; }); },
    uninstall: function () { if (!on) return; on = false; Object.keys(FN).forEach(function (k) { Math[k] = NATIVE[k]; }); }
  };
})();
