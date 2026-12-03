# Multiplayer 1v1: rešerše (2026-12-03)

Cíl: WebRTC DataChannel mezi hráči, signalizace přes Supabase Realtime Broadcast, fallback relay přes Broadcast, lockstep. Vše čistý JS, bez supabase-js.

## 1. Protokol Realtime přes surový WebSocket

Zdroj: https://supabase.com/docs/guides/realtime/protocol

- URL: `wss://<ref>.supabase.co/realtime/v1/websocket?apikey=<KEY>&vsn=2.0.0`. Parametr `vsn` je `1.0.0` (výchozí) nebo `2.0.0`.
- Serializer 1.0.0: textový JSON objekt `{event, topic, payload, ref, join_ref}`.
- Serializer 2.0.0: JSON pole `[join_ref, ref, topic, event, payload]`. Broadcast jde i binárně (první bajt 0x03 push, 0x04 doručení). Binární rámce pro začátek nepotřebujeme.
- Join: `["1","1","realtime:room-abc","phx_join",{"config":{"broadcast":{"ack":false,"self":false},"presence":{"enabled":false},"postgres_changes":[],"private":false}}]`. Odpověď `phx_reply` se `status: "ok"` nebo `"error"` (`response.reason`).
- Heartbeat: nejméně každých 25 s, `[null,"<ref>","phoenix","heartbeat",{}]`.
- Odeslání: `[join_ref, ref, "realtime:room-abc","broadcast",{"type":"broadcast","event":"sig","payload":{...}}]`. Příjem: `[null,null,topic,"broadcast",{"event":"sig","type":"broadcast","payload":{...}}]`.
- Topic má předponu `realtime:`. `self:false` = odesilatel svou zprávu nedostane (a neplatí se).
- Minimální klient (kostra): `ws=new WebSocket(url)`; `onopen` pošle join; `setInterval` 25 s heartbeat; `onmessage` `JSON.parse` a rozlišit `event` (`phx_reply`, `broadcast`, `phx_error`, `phx_close`, `system`); při zavření znovu připojit s novým `ref`. `ref` je rostoucí řetězec čísel.
- Nepotvrzeno: formát klíče. Dokumentace ukazuje `apikey` v URL. Nový `sb_publishable_...` klíč není JWT, dokumentace uvádí jen že `access_token` s prefixem `sb_` se ignoruje. Je nutné vyzkoušet v praxi (join bez access_token).

## 2. Veřejný kanál s publishable klíčem

Zdroj: https://supabase.com/docs/guides/realtime/settings

- Nastavení „Allow public access to channels" je u nových projektů ZAPNUTO. Cituji: kdokoli s anon klíčem může na veřejném kanálu odebírat i vysílat, bez kontroly RLS.
- Když se vypne, každý join se kontroluje proti RLS na `realtime.messages` a klient musí poslat `private:true` (jinak `PrivateOnly`). Privátní kanál: https://supabase.com/docs/guides/realtime/authorization
- Důsledek: stačí `private:false` a klíč z `SB.key`, bez přihlášení. Riziko: kdokoli zná název kanálu a může spamovat nebo odposlouchávat. Název místnosti proto náhodný (128 bit), nic citlivého v signalizaci. Změna nastavení odpojí všechny klienty.
- Ověřit na projektu `ryfhbzotchnirkbtslzf`, že přepínač je opravdu zapnutý (dashboard, Realtime Settings).

## 3. Limity free tieru

Zdroje: https://supabase.com/docs/guides/realtime/limits, https://supabase.com/docs/guides/realtime/pricing, https://supabase.com/docs/guides/platform/manage-your-usage/realtime-messages

- Souběžná připojení 200, zpráv za sekundu 100 (projekt), joinů za sekundu 100, kanálů na připojení 100, broadcast payload 256 KB, zpráv za měsíc 2 000 000 (zahrnuto ve free; přesah ve free není uveden, pravděpodobně omezení).
- Počítání: broadcast = 1 zpráva odeslaná + 1 za každého příjemce. 1v1 bez `self` = 2 zprávy na odeslání. O heartbeatech a joinech dokumentace mlčí.
- Relay, 10 zpráv/s celkem (5 na hráče): 20 započtených zpráv/s x 1200 s = 24 000 na hru, tedy zhruba 80 her za měsíc z 2 M. Při 10 zpráv/s na hráče polovina (~40 her).
- Úspora: jedna zpráva na lockstep tah (např. 5 tahů/s na hráče, povely dávkovat) a posílat jen když je co. Idle tah lze vynechat.
- Jen signalizace: ~20 až 40 zpráv na hru, po započtení příjemců <100. V řádu desetitisíců her za měsíc, kvóta není problém.
- Sekundový limit 100/s (nejasné, zda se počítají i příjemci): při 20/s na relay hru unesou jen ~5 souběžných relay her. P2P hry zatěžují jen krátce. Souběžná připojení: 1 na hráče, ~100 hráčů.

## 4. REST broadcast

Zdroj: https://supabase.com/docs/guides/realtime/broadcast

- Dávka: `POST /realtime/v1/api/broadcast`, hlavička `apikey`, tělo `{"messages":[{"topic","event","payload"}]}` (jen JSON).
- Jedna zpráva: `POST /realtime/v1/api/broadcast/{topic}/events/{event}`, `?private=true` pro privátní kanál, i binárně (`application/octet-stream`).
- K čemu: odeslat bez otevřeného WebSocketu. Pro nás hlavně jako záložní cesta odeslání, nebo „odeslat poslední zprávu při zavření stránky" přes `fetch(..., {keepalive:true})`. Pro tok povelů nevhodné (HTTP request na zprávu, latence). Spadá pod `connect-src` (stávající doména už je povolena).
- Nepotvrzeno: zda je v topicu předpona `realtime:` a zda REST dojde k WS klientům na veřejném kanálu s `private:false`. Otestovat.

## 5. WebRTC bez TURN

- Míra selhání P2P: žádný čerstvý spolehlivý údaj. Nejcitovanější je callstats.io 2016: ~22 % konferencí potřebuje TURN relay (https://webrtchacks.com/usage-stats/). Neověřený údaj ~85 % přímých spojení (Twilio, jen z druhé ruky). Pro hru mezi domácími uživateli (2 hráči) počítejme s 10 až 25 %, hlavně mobilní CGNAT a firemní sítě (symmetric NAT, blokované UDP). Čísla jsou odhad, nutný fallback relay.
- STUN: `stun:stun.l.google.com:19302` je volný bez SLA a bez oficiálních podmínek, jsou hlášené občasné 401 (červen 2025: https://groups.google.com/g/discuss-webrtc/c/0E_B-ijPZiU). `stun:stun.cloudflare.com:3478` je zdarma a neomezený (https://developers.cloudflare.com/realtime/turn/faq/). Doporučení: oba v `iceServers`.
- TURN zdarma:
  - Cloudflare Realtime TURN: prvních 1 000 GB/měsíc zdarma, pak 0,05 USD/GB. Přihlašovací údaje se generují POST na `rtc.live.cloudflare.com/v1/turn/keys/<id>/credentials/generate-ice-servers` s tajným klíčem TURN, který nesmí do klienta (https://developers.cloudflare.com/realtime/turn/generate-credentials/). Vyžaduje účet Cloudflare a server (např. Supabase Edge Function) pro generování. Pro hru ~5 KB/s je 1 000 GB prakticky nevyčerpatelných.
  - Metered Open Relay: 20 GB/měsíc zdarma, TCP/UDP, porty 80/443, údaje z REST s API klíčem po registraci (https://www.metered.ca/tools/openrelay/). Stránka ukazuje i sdílené statické údaje; podmínky nejsou v textu vidět, sdílený veřejný klíč nespoléhat.
  - Oba jsou třetí strany a vyžadují vložit údaje do klienta (Metered API klíč je v klientovi veřejný). Rozhodnutí patří Pavlovi (účet, GDPR: IP adresa hráčů jde k poskytovateli).
- CSP: `connect-src` WebRTC (ICE/STUN/TURN, RTCPeerConnection) neřídí. MDN jej v seznamu řízených API nemá (https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/connect-src). Direktiva `webrtc` je navržená, ale prohlížeče ji (nepotvrzeno) nepodporují, takže je neškodná. Co přidat do CSP: `wss://ryfhbzotchnirkbtslzf.supabase.co` do `connect-src` (dnes je tam jen `https://…supabase.co`, `connect-src` pro WebSocket schéma `wss:` samostatně hlídá; `https:` zdroj ve většině prohlížečů WSS nepokryje, vyzkoušet). Případný REST fallback už je pokrytý.

## 6. Determinismus lockstepu v JS

- `+ - * /` a `Math.sqrt` jsou IEEE-754 přesné, shodné ve všech enginech. `Math.sin/cos/tan/atan2/exp/log/pow` specifikace nepřesně definuje ("implementation-approximated"), výsledky se mohou lišit v posledním bitu. V8 a SpiderMonkey používají různé porty fdlibm, JavaScriptCore knihovní libm. Rozdíly se objevují i mezi verzemi V8. Zdroje: https://codeberg.org/perplexdotgg/bounce/issues/8, https://macwright.com/2020/02/14/math-keeps-changing, https://esdiscuss.org/topic/es6-accuracy-of-special-functions
- Přímé měření bitové shody `Math.pow` a `exp` mezi V8, SM, JSC jsem nenašel. Předpoklad: nelze spoléhat.
- Doporučení:
  1. Simulace (pohyb, boj, AI, náhoda) jen z `+ - * /`, `sqrt`, `Math.floor/abs/min/max` a vlastního PRNG (LCG/xorshift se semínkem na `Math.imul`). Žádný `Math.random`.
  2. Vlastní `sin/cos/atan2` (fdlibm kernel nebo tabulka s 4096 záznamy s lineární interpolací) a vlastní `pow`/`exp` jen pokud se v simulaci používají. Tabulka je nejjednodušší.
  3. Vizuální kód (kamera, efekty, modely) smí používat nativní `Math`. Rozdělit simulaci a vykreslení. Pozor na `Math.hypot` a `Math.fround`.
  4. Pevný krok (např. 20 Hz), zpoždění povelů o 2 až 3 tahy (input delay).
  5. Hash stavu každých N tahů (např. kontrolní součet pozic, HP, zdrojů přes FNV-1a nad `Int32`/zaokrouhlenými hodnotami), výměna po kanálu, při neshodě hlásit desync a ukončit hru. Pořadí iterace entit musí být stejné.
  6. Rizika v tomto projektu: kód je jeden velký skript s `Math.random`, terén `H(x,z)` a úhly přes `atan2`/`sin`/`cos` v pohybu a střelbě. Do lockstepu bude nutný audit celé simulace. Smoke testy používají semínko, to je dobrý základ.
- Alternativa bez determinismu: autoritativní hostitel (jeden hráč simuluje, druhému posílá snímky stavu). Větší provoz, ale nevyžaduje bitovou shodu; zvážit.

## Doporučené pořadí práce

1. Ověřit zapnuté „Allow public access" a spojení surovým WS (vsn 2.0.0, join, broadcast mezi dvěma kartami). Nízká náročnost.
2. Signalizace WebRTC (offer/answer/ICE) přes Broadcast, STUN Google + Cloudflare. Nízká až střední.
3. Relay přes Broadcast s dávkováním po tahu. Střední.
4. Audit determinismu simulace, tabulky sin/cos, hash stavu. Vysoká, rozhoduje o proveditelnosti lockstepu.
5. TURN (Cloudflare přes Edge Function) jen pokud relay nestačí. Vyžaduje souhlas Pavla.

## Nejistoty

- Přesný formát `apikey` pro `sb_publishable_` u WS bez JWT, ověřit prakticky.
- Zda se do limitu 100 zpráv/s počítají i příjemci, a co se stane po vyčerpání 2 M zpráv ve free tieru (zablokování vs. upozornění).
- Heartbeaty a joiny v kvótě zpráv.
- Procento selhání P2P pro dnešní sítě (data jsou z roku 2016).
- Podmínky Google STUN, Metered Open Relay.
- Zda `connect-src https://…` pokryje `wss://` ve všech prohlížečích (přidat `wss:` explicitně).
- Bitová shoda `Math.pow/exp/atan2` mezi V8/SM/JSC nebyla změřena.
