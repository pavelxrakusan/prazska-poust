// Síťový transport pro multiplayer 1v1 (fáze 8, úkol 5). Bez knihoven.
// window.PPNET.open(druh, kód, volby) vrátí transport s jednotným rozhraním:
//   t.send(obj[, to])  pošle zprávu soupeři (obálka {f: moje id, to: id adresáta / soupeře nebo null = všem, d: obj})
//   t.onmsg(obj, from) příchozí zpráva (jen pro mě nebo pro všechny), from = id odesílatele (určuje transport, ne tělo zprávy)
//   t.onstate(stav, info)  'connecting' | 'open' | 'closed' | 'error'; info.path = 'bc' | 'rt' | 'p2p'
//   t.peer(id, jsemHost)   po handshaku: s kým mluvím (zprávy od jiných id se zahazují); u p2p host zahájí WebRTC
//   t.close()
// Druhy: 'bc' (BroadcastChannel, jen jeden počítač / testy), 'rt' (Supabase Realtime Broadcast přes WebSocket, Phoenix vsn 2.0.0),
// 'p2p' (WebRTC DataChannel, signalizace přes rt; když spojení do 8 s nevznikne nebo spadne, zprávy jdou dál přes rt).
(function () {
  'use strict';
  var MAXLEN = 65536;   // max. délka jedné zprávy (znaky JSON)
  function rid() {
    var a = new Uint32Array(2);
    crypto.getRandomValues(a);
    return a[0].toString(36) + a[1].toString(36);
  }
  function parse(s) {
    if (typeof s !== 'string' || s.length > MAXLEN) return null;
    try { var o = JSON.parse(s); return (o && typeof o === 'object' && !Array.isArray(o)) ? o : null; } catch (e) { return null; }
  }
  // společný základ: obálka, filtr adresáta a odesílatele
  function base(kind) {
    var t = { kind: kind, path: kind, id: rid(), peerId: null, state: 'connecting', onmsg: null, onstate: null, closed: false };
    t._state = function (s, info) {
      t.state = s;
      if (t.onstate) { try { t.onstate(s, Object.assign({ path: t.path }, info || {})); } catch (e) { console.warn('mp onstate', e); } }
    };
    // env = rozbalená obálka; vrací true, když byla předána hře
    t._rx = function (env) {
      if (!env || typeof env !== 'object' || typeof env.f !== 'string' || env.f.length > 40 || env.f === t.id) return false;
      if (env.to != null && env.to !== t.id) return false;
      if (!env.d || typeof env.d !== 'object' || Array.isArray(env.d)) return false;
      // cizí odesílatel: propustit jen hello (hra mu odpoví deny 'full'), vše ostatní zahodit
      if (t.peerId && env.f !== t.peerId && !(env.d.t === 'hello' && env.to == null)) return false;
      if (t.onmsg) { try { t.onmsg(env.d, env.f); } catch (e) { console.warn('mp onmsg', e); } }
      return true;
    };
    t._env = function (obj, to) { return { f: t.id, to: to !== undefined ? to : t.peerId, d: obj }; };
    t.peer = function (id) { t.peerId = id; };
    return t;
  }

  // ---------- BroadcastChannel ----------
  function openBC(room) {
    var t = base('bc'), ch = new BroadcastChannel('pp-mp-' + room);
    ch.onmessage = function (ev) { if (!t.closed) t._rx(parse(ev.data)); };
    t.send = function (obj, to) {
      if (t.closed) return false;
      var s = JSON.stringify(t._env(obj, to));
      if (s.length > MAXLEN) { console.warn('mp: zpráva je příliš dlouhá'); return false; }
      ch.postMessage(s);
      return true;
    };
    t.close = function () { if (t.closed) return; t.closed = true; try { ch.close(); } catch (e) { } t._state('closed'); };
    setTimeout(function () { if (!t.closed) t._state('open'); }, 0);
    return t;
  }

  // ---------- Supabase Realtime (Phoenix, vsn 2.0.0) ----------
  // o.url = https://<ref>.supabase.co, o.key = publishable klíč. Veřejný kanál realtime:pp-mp-<kód>, broadcast bez self a ack.
  function openRT(room, o, t) {
    t = t || base('rt');
    var topic = 'realtime:pp-mp-' + room, ws = null, ref = 0, joinRef = null, joined = false, hb = null, retry = 0, rtimer = null, queue = [];
    var url = String(o.url).replace(/^https:/, 'wss:') + '/realtime/v1/websocket?apikey=' + encodeURIComponent(o.key) + '&vsn=2.0.0';
    var dec = typeof TextDecoder !== 'undefined' ? new TextDecoder() : null;
    function raw(arr) { if (ws && ws.readyState === 1) { ws.send(JSON.stringify(arr)); return true; } return false; }
    function nref() { ref++; return String(ref); }
    function onBroadcast(pl) {   // pl = {type:'broadcast', event, payload}
      if (!pl || typeof pl !== 'object') return;
      var env = pl.payload;
      if (typeof env === 'string') env = parse(env);
      if (t._rxRT) t._rxRT(env); else t._rx(env);
    }
    // binární rámce vsn 2.0.0: 4 = user broadcast (realtime-js), 2 = broadcast (Phoenix V2)
    function onBinary(buf) {
      if (!dec || !(buf instanceof ArrayBuffer) || buf.byteLength > MAXLEN + 512) return;
      var v = new DataView(buf), kind = v.getUint8(0), off, ts, es, ms, enc, ev, pl;
      try {
        if (kind === 4) {
          ts = v.getUint8(1); es = v.getUint8(2); ms = v.getUint8(3); enc = v.getUint8(4); off = 5;
          off += ts; ev = dec.decode(buf.slice(off, off + es)); off += es + ms;
          if (enc !== 1) return;
          pl = parse(dec.decode(buf.slice(off)));
          onBroadcast({ type: 'broadcast', event: ev, payload: pl });
        } else if (kind === 2) {
          ts = v.getUint8(1); es = v.getUint8(2); off = 3 + ts + es;
          pl = parse(dec.decode(buf.slice(off)));
          if (pl && pl.payload !== undefined) onBroadcast(pl); else onBroadcast({ type: 'broadcast', payload: pl });
        }
      } catch (e) { /* poškozený rámec: zahodit */ }
    }
    function connect() {
      if (t.closed) return;
      joined = false;
      try { ws = new WebSocket(url); } catch (e) { schedule(); return; }
      ws.binaryType = 'arraybuffer';
      ws.onopen = function () {
        joinRef = nref();
        raw([joinRef, joinRef, topic, 'phx_join', { config: { broadcast: { self: false, ack: false }, presence: { enabled: false }, postgres_changes: [], private: false } }]);
        clearInterval(hb);
        hb = setInterval(function () { raw([null, nref(), 'phoenix', 'heartbeat', {}]); }, 25000);
      };
      ws.onmessage = function (ev) {
        if (typeof ev.data !== 'string') { onBinary(ev.data); return; }
        if (ev.data.length > MAXLEN + 512) return;
        var a; try { a = JSON.parse(ev.data); } catch (e) { return; }
        if (!Array.isArray(a) || a.length < 5) return;
        var event = a[3], pl = a[4];
        if (event === 'phx_reply' && a[1] === joinRef && a[2] === topic) {
          if (pl && pl.status === 'ok') {
            joined = true; retry = 0;
            t._state('open', { relay: true });
            var q = queue; queue = [];
            q.forEach(function (m) { push(m); });
          } else {
            t._state('error', { why: 'join', reason: pl && pl.response && pl.response.reason });
            try { ws.close(); } catch (e) { }
          }
        } else if (event === 'broadcast' && a[2] === topic) onBroadcast(pl);
        else if ((event === 'phx_error' || event === 'phx_close') && a[2] === topic) { try { ws.close(); } catch (e) { } }
      };
      ws.onclose = function () { joined = false; clearInterval(hb); hb = null; if (!t.closed) { t._state('connecting', { reconnect: true }); schedule(); } };
      ws.onerror = function () { };
    }
    function schedule() {   // nové připojení s rostoucí prodlevou (1, 2, 4, 8, max 10 s)
      if (t.closed || rtimer) return;
      var d = Math.min(10000, 1000 * Math.pow(2, retry++));
      rtimer = setTimeout(function () { rtimer = null; connect(); }, d);
    }
    function push(env) {
      return raw([joinRef, nref(), topic, 'broadcast', { type: 'broadcast', event: 'm', payload: env }]);
    }
    t.sendRT = function (env) {
      if (t.closed) return false;
      if (JSON.stringify(env).length > MAXLEN) { console.warn('mp: zpráva je příliš dlouhá'); return false; }
      if (!joined) {   // fronta do znovupřipojení; ping/pong by po výpadku byly staré, ty se nefrontují
        var dt = env && env.d && env.d.t;
        if (dt !== 'ping' && dt !== 'pong' && queue.length < 300) queue.push(env);
        return false;
      }
      return push(env);
    };
    t.send = function (obj, to) { return t.sendRT(t._env(obj, to)); };
    t.closeRT = function () { clearInterval(hb); clearTimeout(rtimer); try { if (ws) ws.close(); } catch (e) { } };
    t.close = function () { if (t.closed) return; t.closed = true; t.closeRT(); t._state('closed'); };
    connect();
    return t;
  }

  // ---------- WebRTC DataChannel se signalizací a zálohou přes rt ----------
  var ICE = [{ urls: ['stun:stun.l.google.com:19302', 'stun:stun.cloudflare.com:3478'] }];
  function openP2P(room, o) {
    var t = base('p2p');
    t.path = 'rt';
    openRT(room, o, t);
    var sendRT = t.send, pc = null, dc = null, host = false, tmo = null, pend = [], remoteSet = false;
    function sig(s) { t.sendRT({ f: t.id, to: t.peerId, s: s }); }
    function dcUp(ch) {
      dc = ch;
      ch.onopen = function () { clearTimeout(tmo); t.path = 'p2p'; t._state('open', { p2p: true }); };
      ch.onclose = function () { if (dc === ch) { dc = null; if (!t.closed) { t.path = 'rt'; t._state('open', { relay: true, p2pLost: true }); } } };
      ch.onmessage = function (ev) { if (!t.closed) t._rx(parse(ev.data)); };
    }
    function mkPC() {
      if (pc || typeof RTCPeerConnection === 'undefined') return;
      pc = new RTCPeerConnection({ iceServers: ICE });
      pc.onicecandidate = function (ev) { if (ev.candidate) sig({ k: 'ice', c: ev.candidate.toJSON ? ev.candidate.toJSON() : ev.candidate }); };
      pc.onconnectionstatechange = function () {
        if (pc && (pc.connectionState === 'failed' || pc.connectionState === 'closed') && !t.closed) { t.path = 'rt'; t._state('open', { relay: true, p2pLost: true }); }
      };
      pc.ondatachannel = function (ev) { dcUp(ev.channel); };
      tmo = setTimeout(function () { if (!dc || dc.readyState !== 'open') t._state('open', { relay: true, p2pTimeout: true }); }, 8000);
    }
    function addIce(c) { if (!pc) return; pc.addIceCandidate(c).catch(function () { }); }
    // signalizační zprávy (obálka s polem s místo d); hra je nevidí
    t._rxRT = function (env) {
      if (!env || typeof env !== 'object' || typeof env.f !== 'string' || env.f === t.id) return;
      if (env.s && typeof env.s === 'object') {
        if (env.to !== t.id || (t.peerId && env.f !== t.peerId)) return;
        var s = env.s;
        if (s.k === 'offer' && !host && typeof s.sdp === 'string' && s.sdp.length < 20000) {
          mkPC();
          if (!pc) return;
          pc.setRemoteDescription({ type: 'offer', sdp: s.sdp }).then(function () {
            remoteSet = true; pend.forEach(addIce); pend = [];
            return pc.createAnswer();
          }).then(function (a) { return pc.setLocalDescription(a); }).then(function () {
            sig({ k: 'answer', sdp: pc.localDescription.sdp });
          }).catch(function (e) { console.warn('p2p answer', e); });
        } else if (s.k === 'answer' && host && pc && typeof s.sdp === 'string' && s.sdp.length < 20000) {
          pc.setRemoteDescription({ type: 'answer', sdp: s.sdp }).then(function () { remoteSet = true; pend.forEach(addIce); pend = []; }).catch(function (e) { console.warn('p2p remote', e); });
        } else if (s.k === 'ice' && s.c && typeof s.c === 'object') {
          if (remoteSet) addIce(s.c); else if (pend.length < 50) pend.push(s.c);
        }
        return;
      }
      t._rx(env);
    };
    function resetPC() {   // nový soupeř (např. host po přenačtení stránky): staré WebRTC spojení zahodit
      clearTimeout(tmo);
      try { if (dc) dc.close(); } catch (e) { }
      try { if (pc) pc.close(); } catch (e) { }
      dc = null; pc = null; remoteSet = false; pend = []; t.path = 'rt';
    }
    t.peer = function (id, isHost) {
      if (t.peerId && id !== t.peerId && (pc || dc)) resetPC();
      t.peerId = id; host = !!isHost;
      if (!host || pc) return;
      mkPC();
      if (!pc) return;
      dcUp(pc.createDataChannel('pp', { ordered: true }));
      pc.createOffer().then(function (of) { return pc.setLocalDescription(of); }).then(function () {
        sig({ k: 'offer', sdp: pc.localDescription.sdp });
      }).catch(function (e) { console.warn('p2p offer', e); });
    };
    t.send = function (obj, to) {
      if (t.closed) return false;
      if (dc && dc.readyState === 'open' && (to === undefined || to === t.peerId)) {
        var s = JSON.stringify(t._env(obj, to));
        if (s.length > MAXLEN) { console.warn('mp: zpráva je příliš dlouhá'); return false; }
        try { dc.send(s); return true; } catch (e) { /* spadne na rt */ }
      }
      return sendRT(obj, to);
    };
    t.sendRelay = function (obj, to) { return t.closed ? false : sendRT(obj, to); };   // vždy přes server (záloha, když DataChannel spadl jen na jedné straně)
    var closeAll = t.close;
    t.close = function () { clearTimeout(tmo); try { if (dc) dc.close(); } catch (e) { } try { if (pc) pc.close(); } catch (e) { } dc = null; pc = null; closeAll(); };
    return t;
  }

  window.PPNET = {
    MAXLEN: MAXLEN,
    open: function (kind, room, o) {
      if (kind === 'bc') return openBC(room);
      if (kind === 'rt') return openRT(room, o || {});
      return openP2P(room, o || {});
    }
  };
})();
