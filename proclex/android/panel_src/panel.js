//#PANEL
const $ = id => document.getElementById(id), LS = localStorage;
const FLAGKEY = { sig: "sig_active", rx: "rx_active", tx: "tx_active", all: "scope_all", self: "scope_self", kish: "halted" };
const nodeHex = n => (n ? n.toString(16) : "");
let cfg = JSON.parse(LS.getItem("pl.cfg2") || "null") || { radio: "", chan: 1, pins: {}, nodes: [["Node A", 0], ["Node B", 0], ["Node C", 0], ["Node D", 0]] };
let st = JSON.parse(LS.getItem("pl.st2") || "{}"), tgt = "*", armed = null, radioState = "not connected";
const save = () => { LS.setItem("pl.cfg2", JSON.stringify(cfg)); LS.setItem("pl.st2", JSON.stringify(st)); };
const stOf = n => st[n[0]] || (st[n[0]] = mkState());
const TILES = [["Halt", "kish", 1], ["Resume", "kish -neg"], ["Sig on", "sig"], ["Sig off", "sig -neg"], ["Rx on", "rx"], ["Rx off", "rx -neg"], ["Tx on", "tx"], ["Tx off", "tx -neg"], ["Scope all", "all"], ["Scope self", "self"]];
const msg = (t, bad) => { $("msg").textContent = t; $("msg").className = bad ? "bad" : "ok"; };
const rnd32 = () => 1 + Math.floor(Math.random() * 0xFFFFFFFE);
const toks = () => $("dir").value.trim().split(/\s+/).filter(Boolean);
function check() { try { $("cm").textContent = formatBranches(compileDirective(toks())); $("cm").className = "mono mut"; return true; } catch (e) { $("cm").textContent = $("dir").value.trim() ? e.message : ""; $("cm").className = "mono bad"; return false; } }
function gpioFor(s) {
  let m = 0n, v = 0n; const un = [];
  for (const t of new Set(s._t || [])) {
    const pin = cfg.pins[t]; if (pin === undefined || pin === null) { un.push(t); continue; }
    const b = 1n << BigInt(pin); m |= b; if (s[FLAGKEY[t]]) v |= b;
  }
  return { m, v, un };
}
async function fire(d) {
  const t = d.trim().split(/\s+/).filter(Boolean);
  try { compileDirective(t); } catch (e) { return msg(e.message, 1); }
  const list = tgt === "*" ? cfg.nodes : [cfg.nodes[+tgt]], lines = [], live = !!(window.Android && Android.bleSend);
  for (const n of list) {
    if (!n[1]) { lines.push(`${n[0]}: no node number set (Setup)`); continue; }
    const s = stOf(n), before = JSON.stringify(s); s._t = [];
    try { execDirective(s, t); } catch (e) { return msg(e.message, 1); }
    const g = gpioFor(s), un = g.un.length ? ` · no pin set for ${g.un.join(", ")}` : "";
    if (g.m === 0n) { lines.push(`${n[0]}: nothing to write${un || " (no hardware flag changed)"}`); continue; }
    const hex = toHexStr(toRadioWrite({ to: n[1], channel: cfg.chan, mask: g.m, value: g.v, id: rnd32() }));
    const r = live ? Android.bleSend(hex) : "ok";
    if (r !== "ok") { st[n[0]] = JSON.parse(before); lines.push(`${n[0]}: NOT sent: ${r}`); continue; }
    lines.push(`${n[0]}: GPIO mask 0x${g.m.toString(16)} value 0x${g.v.toString(16)} ${live ? "sent" : "(preview: no radio bridge)"}${un}\n    ${hex}`);
  }
  save(); render(); $("res").textContent = lines.join("\n"); msg(live ? "Done." : "Preview only: open the app on a phone to reach a radio.");
}
function render() {
  $("hdr").textContent = radioState;
  $("chips").innerHTML = [["All nodes", "*"]].concat(cfg.nodes.map((n, i) => [n[0], "" + i])).map(([l, v]) => `<button data-v="${v}" class="${v === tgt ? "on" : ""}">${l}</button>`).join("");
  $("nodes").innerHTML = cfg.nodes.map((n, i) => { const s = stOf(n); return `<div class="card"><div style="display:flex;justify-content:space-between"><b>${n[0]} <span class="mono mut">${n[1] ? "!" + nodeHex(n[1]) : "no number"}</span></b><span class="tag ${s.halted ? "h" : ""}">${s.halted ? "HALTED" : "running"}</span></div>
  <div class="mono mut">sig ${+s.sig_active} · rx ${+s.rx_active} · tx ${+s.tx_active} · ${s.scope_all ? "all" : "self"}</div><button data-f="${i}" style="width:100%;margin-top:8px">Forget assumed state</button></div>`; }).join("");
}
function renderSetup() {
  $("chan").value = cfg.chan;
  $("pins").innerHTML = Object.keys(FLAGKEY).map(t => `<div class="row2" style="margin-bottom:6px"><span style="flex:0 0 60px;padding-top:10px" class="mono">${t}</span><input data-p="${t}" inputmode="numeric" placeholder="GPIO pin" value="${cfg.pins[t] ?? ""}"></div>`).join("");
  $("nl").innerHTML = cfg.nodes.map((n, i) => `<div class="row2" style="margin-bottom:6px"><input data-n="${i}" value="${n[0]}"><input data-i="${i}" class="mono" placeholder="node number (hex)" value="${nodeHex(n[1])}"></div>`).join("");
  let devs = []; try { devs = JSON.parse((window.Android && Android.bleDevices && Android.bleDevices()) || "[]"); } catch (e) {}
  $("rad").innerHTML = devs.length ? devs.map(d => `<option value="${d.addr}" ${d.addr === cfg.radio ? "selected" : ""}>${d.name} (${d.addr})</option>`).join("") : "<option value=''>no paired devices</option>";
  $("rst").textContent = radioState;
}
window.onBle = s => { radioState = s === "ready" ? "radio ready" : "radio: " + s; $("hdr").textContent = radioState; $("rst").textContent = radioState; $("rcon").textContent = s === "ready" || s === "connecting" ? "Disconnect" : "Connect"; };
$("tiles").innerHTML = TILES.map(([l, d, x], i) => `<button data-t="${i}" class="${x ? "danger" : ""}">${l}</button>`).join("");
$("keys").innerHTML = LEXICON.filter(t => !RESERVED_TOKENS.has(t)).map(t => `<button data-k="${t}">${t}</button>`).join("") + `<button data-k="⌫">⌫</button><button data-k="✕">✕</button>`;
document.body.addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return; const d = b.dataset;
  if (d.v !== undefined) { tgt = d.v; render(); }
  else if (d.t !== undefined && b.closest("nav") === null) { const [l, dir, x] = TILES[+d.t];
    if (x && armed !== d.t) { armed = d.t; b.classList.add("armed"); b.textContent = "Tap again"; setTimeout(() => { armed = null; b.classList.remove("armed"); b.textContent = l; }, 3000); } else { armed = null; fire(dir); b.classList.remove("armed"); b.textContent = l; } }
  else if (d.k) { const v = $("dir").value; $("dir").value = d.k === "✕" ? "" : d.k === "⌫" ? v.trim().split(/\s+/).slice(0, -1).join(" ") : (v.trim() + " " + d.k).trim(); check(); }
  else if (b.id === "send") { if (check()) fire($("dir").value); else msg("Fix the directive first.", 1); }
  else if (d.f !== undefined) { delete st[cfg.nodes[+d.f][0]]; save(); render(); }
  else if (b.id === "rcon") { if (!(window.Android && Android.bleConnect)) return msg("No radio bridge here: install the app on a phone.", 1);
    if (/ready|connecting/.test(radioState)) { Android.bleClose(); window.onBle("closed"); } else if ($("rad").value) { cfg.radio = $("rad").value; save(); Android.bleConnect(cfg.radio); } else msg("Pair your radio in Android Bluetooth settings first.", 1); }
  else if (b.id === "saveb") { try {
      const chan = parseInt($("chan").value, 10); if (!(chan >= 0 && chan <= 7)) throw new Error("Channel index must be 0 to 7.");
      const pins = {}; document.querySelectorAll("[data-p]").forEach(i => { const v = i.value.trim(); if (v === "") return; const p = Number(v); if (!Number.isInteger(p) || p < 0 || p > 63) throw new Error(`Pin for ${i.dataset.p} must be a whole number 0 to 63.`); if (p === 34) throw new Error("Pin 34 is WisBlock IO2: it switches 3V3_S power to the sensor slots (GPS, sensors) on RAK4631 radios such as the Atlavox M1 and Beacon. Use IO4 (pin 4) instead."); pins[i.dataset.p] = p; });
      const used = Object.values(pins); if (new Set(used).size !== used.length) throw new Error("Two flags share a pin.");
      const nodes = cfg.nodes.map((n, i) => { const raw = document.querySelector(`[data-i="${i}"]`).value.trim().replace(/^!|^0x/i, ""); const id = raw === "" ? 0 : parseInt(raw, 16);
        if (raw !== "" && !(/^[0-9a-f]{1,8}$/i.test(raw) && id > 0)) throw new Error(`${n[0]}: node number must be 1 to 8 hex digits.`); return [document.querySelector(`[data-n="${i}"]`).value || n[0], id]; });
      cfg.chan = chan; cfg.pins = pins; cfg.nodes = nodes; save(); render(); msg("Saved."); } catch (er) { msg(er.message, 1); } }
  if (b.closest("nav")) { document.querySelectorAll(".tab").forEach((s, i) => s.classList.toggle("on", "" + i === d.t)); document.querySelectorAll("nav button").forEach(x => x.classList.toggle("on", x === b)); if (d.t === "2") renderSetup(); }
});
$("dir").oninput = check; render();
//#ENDPANEL
</script></body></html>
