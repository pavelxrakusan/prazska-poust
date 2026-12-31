'use strict';
// Šifrování tokenu heslem (WebCrypto): PBKDF2-SHA256 -> AES-GCM-256. Žádné knihovny, nic se neodesílá.
var PPK = (function () {
  var ITER = 600000;
  function b64(buf) {
    var u = new Uint8Array(buf), s = '';
    for (var i = 0; i < u.length; i++) s += String.fromCharCode(u[i]);
    return btoa(s);
  }
  function unb64(s) {
    var b = atob(String(s)), u = new Uint8Array(b.length);
    for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
    return u;
  }
  function ok() { return !!(window.crypto && window.crypto.subtle); }
  function derive(pw, salt, iter) {
    var enc = new TextEncoder();
    return crypto.subtle.importKey('raw', enc.encode(pw), 'PBKDF2', false, ['deriveKey']).then(function (m) {
      return crypto.subtle.deriveKey({ name: 'PBKDF2', salt: salt, iterations: iter, hash: 'SHA-256' }, m, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
    });
  }
  function encrypt(token, pw) {
    var salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
    return derive(pw, salt, ITER).then(function (k) {
      return crypto.subtle.encrypt({ name: 'AES-GCM', iv: iv }, k, new TextEncoder().encode(token));
    }).then(function (ct) {
      return { v: 1, kdf: 'PBKDF2-SHA256', iter: ITER, salt: b64(salt), iv: b64(iv), ct: b64(ct) };
    });
  }
  function decrypt(obj, pw) {
    if (!obj || obj.v !== 1 || obj.kdf !== 'PBKDF2-SHA256' || !(obj.iter >= 100000 && obj.iter <= 5000000)) return Promise.reject(new Error('format'));
    var salt, iv, ct;
    try { salt = unb64(obj.salt); iv = unb64(obj.iv); ct = unb64(obj.ct); } catch (e) { return Promise.reject(new Error('format')); }
    return derive(pw, salt, obj.iter).then(function (k) {
      return crypto.subtle.decrypt({ name: 'AES-GCM', iv: iv }, k, ct);
    }).then(function (pt) { return new TextDecoder().decode(pt); });
  }
  return { ok: ok, encrypt: encrypt, decrypt: decrypt };
}());
