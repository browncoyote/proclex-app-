# proclex v1.3.0

Compact, fail-closed 5-bit command directive compiler, authenticated wire envelope with per-stream replay tracking, token ACLs, ACK support, and a `NodeState` execution engine.

## Execution Semantics (normative)

These rules are pinned by tests in `test_proclex_core.py`.

- **Accumulation.** `wait`, `cyk`, `vec` (numeric targets) and `mora`, `kael` (counters) add their data slot (default `1`); `-neg` subtracts. Every value saturates in `[0, 65535]`.
- **`rpt Dn`** repeats the *previous numeric step* `n` more times (default `1`; `rpt D0` is a no-op; `rpt -neg` repeats the inverse). `wait D2 rpt D3` → `+2`, then `+2` three more times = `+8`. `<` / `>` clamp at the point where they appear; `rpt` does not re-apply them.
- **Branches.** A branch is selected when its condition *and* trailing guard pass. A failed guard stops the whole `IF/ELIF/ELSE` chain (no fall-through to `ELSE`). A selected branch owns the chain even if a halt gates its actions.
- **Halt.** `kish` halts the node immediately and gates every later item, including later clauses of the same directive (so `kish & clr` cannot undo its own halt). The only item that passes a halt is `kish -neg`. If a node *starts* a branch halted and that branch contains `kish -neg`, the unhalt is applied first, so `&` order does not matter (`kish -neg & mora` ≡ `mora & kish -neg`). While halted, `rst`, `clr`, and everything else are gated; `NodeState.last_gated` reports it.
- **Role-dependent tokens.** `tx`, `rx`, `sig` are conditions when more condition/action tokens follow and actions when they end the branch/clause: `f sig tx mora` means *if sig and tx then mora*; `f sig tx` means *if sig then tx*.
- **Two different "all".** The `all` token sets directive scope; `FLAG_BROADCAST` (`dst_node_id = 0xFFFF`) controls who may receive the packet. A unicast packet carrying `all` is legal.

## Security & Wire Notes

- **Authenticated, not encrypted.** The MAC covers integrity and origin only; tokens travel in plaintext unless the transport encrypts them.
- **64-bit truncated HMAC tag.** Fine for low-rate radio links; rotate keys and watch rejection counts on faster links.
- **Source binding is mandatory.** `allowed_src_by_key_id` is a required keyword on every v2 pack/unpack. Give each operator their own `key_id` so one key holder cannot impersonate another.
- **Token ACLs are opt-in and per token.** `allowed_tokens_by_key_id` restricts what each `key_id` may send. It works on tokens, not meanings: forbidding "unhalt" means forbidding `-neg` for that key. Omitting the map allows everything.
- **Keys.** At least 16 bytes (`MIN_KEY_BYTES`); derive from passphrases with `derive_key_from_passphrase` (PBKDF2-HMAC-SHA256).
- **Replay protection.** `ReplayTracker` keeps a 64-packet sliding window per `(kind, key_id, src_node_id)`, with `cmd` and `ack` streams independent. The tracker is checked only after the MAC verifies, so strangers cannot burn counters. It is functional: `unpack_*` returns the next tracker, and the caller must keep it.
- **Persist, then execute.** Use `execute_with_persisted_tracker` so a crash between receive and execute cannot replay a command after reboot. If persisting fails, nothing executes.
- **Counters only move forward.** `resync_stream` is a local operator action (not a wire message) that skips a stream *forward* and marks everything at or below the new counter as consumed. It refuses to move backwards, because a rewind would re-open every packet an eavesdropper already captured. A sender that lost its counter should be given a new `key_id`, not rewound.
- **Snapshots are versioned.** `ReplayTracker.to_dict()` writes `"version": 2`; `from_dict` validates every field (kind, id ranges, bitmap width, duplicates). Pre-1.3.0 snapshots are refused unless `allow_legacy=True`, which loads every entry as a `cmd` stream.
- **Wire v1 is deprecated.** `pack_envelope` / `unpack_envelope` in `proclex_core.py` emit `DeprecationWarning`: replay checking is optional and stateless, and there is no source binding or key check. Use `proclex_envelope_v2`.

## 5-Bit Lexicon (Codes 0–31)

| Code | Token | Role / Notes |
| :--- | :--- | :--- |
| 0 | `res0` | Reserved |
| 1 | `f` | Conditional / trailing guard marker |
| 2 | `l` | Else / elif branch separator |
| 3 | `&` | Parallel action clause separator |
| 4 | `-neg` | Negation modifier |
| 5 | `rpt` | Repeat modifier (requires preceding numeric target: `wait`, `cyk`, or `vec`) |
| 6 | `D0` | Data slot 0 |
| 7 | `D1` | Data slot 1 |
| 8 | `D2` | Data slot 2 |
| 9 | `D3` | Data slot 3 |
| 10 | `D4` | Data slot 4 |
| 11 | `<` | Less-than comparison / upper clamp |
| 12 | `>` | Greater-than comparison / lower clamp |
| 13 | `self` | Self scope flag / condition |
| 14 | `all` | All scope flag / condition (independent of `FLAG_BROADCAST`) |
| 15 | `tx` | Transmit flag / condition (role depends on context) |
| 16 | `rx` | Receive flag / condition (role depends on context) |
| 17 | `sig` | Signal flag / condition (role depends on context) |
| 18 | `vec` | Vector numeric metric / action |
| 19 | `mora` | `mora` counter action |
| 20 | `kish` | Halt (`halted`) action |
| 21 | `rst` | Reset (`rst -neg` snapshots baseline, `rst` resets defaults) |
| 22 | `clr` | Clear (`clr -neg` restores baseline, `clr D0..D4` clears slot) |
| 23 | `kael` | `kael` counter action |
| 24 | `wait` | Wait numeric metric / action / condition |
| 25 | `cyk` | Cycle numeric metric / action / condition |
| 26 | `green` | Healthy predicate condition |
| 27 | `red` | Alert/red predicate condition |
| 28 | `res28` | Reserved |
| 29 | `res29` | Reserved |
| 30 | `res30` | Reserved |
| 31 | `res31` | Reserved |

## Files

- `proclex_core.py` — 5-bit packer/unpacker, grammar compiler, fail-closed `TOKEN_RULES` validator, deprecated wire-v1 envelope.
- `proclex_envelope_v2.py` — key strength and PBKDF2 helper, mandatory source binding, token ACLs, domain-separated sliding-window `ReplayTracker` (forward-only `resync_stream`, versioned validated snapshots), ACK framing.
- `proclex_engine.py` — `NodeState` execution engine (semantics above) and persist-then-execute helper.
- `test_proclex_core.py` — 50+ unit and seeded property tests (`python3 -m unittest`).
- `tools/diff_js_py.py` — differential test of the validator embedded in `proclex.html` against `proclex_core.py` (needs `node`; run from the project root).
- `proclex.html` — single-file 4-node lab in a Tokyo Night theme (live SVG node map, nodes A–D, operators Alpha and Bravo, lossy/bit-flip link, Eve attack buttons, live packet inspector; responsive for phone and desktop) with a built-in field guide. Same validator as the Python core; its engine is a port of `proclex_engine.py`, checked against it on 30,000 random cases.

## Changelog

### 1.3.0 (breaking: semantics and snapshot format)

- **Changed:** `rpt Dn` now repeats the previous step `n` more times (was: step and count both `n`, so `wait D2 rpt D3` gave 11; now 8).
- **Changed:** all counters saturate at 65535.
- **Changed:** unhalting is order-independent for a node that starts halted.
- **Changed:** `resync_stream` is forward-only and consumes the whole window below the new counter.
- **Changed:** replay snapshots carry `"version": 2` and a stream `kind`; legacy snapshots need `allow_legacy=True`; `from_dict` validates strictly.
- **Deprecated:** wire-v1 `pack_envelope` / `unpack_envelope`.
- **Added:** `NodeState.last_gated`, `tools/diff_js_py.py`, and restored coverage (frame corruption, 255-token size, v2 bit-flip, replay reordering, persistence, engine semantics, seeded property checks).

## Android app and CI

`android/` holds the Proclex Panel app (see `android/README.md`). `.github/workflows/ci.yml` runs on every push and pull request:

1. **test**: unit/property tests, the JS-vs-Python validator differential, and a staleness check on the generated panel page.
2. **apk**: builds the debug APK and uploads it as an artifact (Actions run page → *proclex-panel-apk*).
3. **release**: on a tag such as `v1.3.0`, attaches the APK to a GitHub Release.

`git tag v1.3.0 && git push --tags` publishes a build. The Android project has not been compiled by its author; the first CI run is its first real build.

## Talking to Meshtastic radios (firmware Remote Hardware)

The destination radios run **stock Meshtastic firmware**, which cannot execute proclex. What it can do is the **Remote Hardware module**: a `WRITE_GPIOS` message sets pins on a remote node. So proclex flag tokens are mapped onto pins, and the app writes them through the radio it is paired with.

    phone app --Bluetooth (firmware client API)--> your radio --LoRa--> node radios (GPIO pins change)

- **Tokens to pins.** `sig rx tx all self kish` each map to a GPIO pin you choose in Setup (`kish` high = halted, `kish -neg` low). A directive runs against the app's model of each node (so conditionals work), and the app writes only the pins whose flags that directive assigned. Counters, `wait/cyk/vec`, `rst`, `clr` have no hardware meaning and change only the model.
- **No Meshtastic app in the path.** The app is a client of the firmware's Bluetooth service (UUIDs from Meshtastic-Android 2.8.4) and speaks `ToRadio` protobufs. The radio accepts one client at a time, so disconnect the Meshtastic app first.
- **Why not through the Meshtastic app:** since 2.8.0 it has no third-party API (the AIDL service was removed); it only accepts shared text.
- **Radio setup (once per radio).** Enable the module (`meshtastic --set remote_hardware.enabled true`), create a channel named `gpio`, install it on the local and remote nodes, and list usable pins (`available_pins`, or `allow_undefined_pin_access`). Put that channel's index in Setup.
- **Security, honestly.** The firmware's only protection for this feature is the `gpio` channel key. proclex's HMAC, replay window and token ACLs are **not** on this path (stock firmware cannot verify them). Keep the channel private; writes are idempotent (levels, not toggles), so a replay re-applies an old level.
- **`halted` is a phone-side interlock.** The firmware does not know a node is "halted"; the panel simply stops writing to it, and the halt pin lets your hardware react.
- **Assumed state.** Nothing reads pins back yet (`READ_GPIOS` / `WATCH_GPIOS` are the next step), so node state is a model.
- `proclex_gpio.py` is the Python twin (encoder + token-to-pin mapping) for the planned Linux CLI; `tools/verify_meshtastic_proto.py` checks both encoders against the official protobufs. The older `PX1:` text transport (`proclex_transport.py`) remains for sharing envelopes as text.

## Atlavox M1 and Beacon (RAK4631) wiring notes

Both are RAK WisBlock radios (nRF52840). Nothing is broken out on the outside of the case: to switch something, open it and wire a relay module or LED to a WisBlock IO pin (the M1 has no screen or buttons; the base has sensor slots).

| WisBlock | GPIO number | Use |
|---|---|---|
| IO4 | **4** | free: the recommended first output |
| IO2 | 34 | **do not use**: switches 3V3_S power to the sensor slots (GPS, sensors). The panel refuses it. |
| IO1 | 17 | GPS pulse-per-second input when a GPS module is fitted |
| (LEDs) | 35 green, 36 blue | driven by the firmware (heartbeat / notifications), so they will fight your writes |
| IO5 / IO6 | 9 / 10 | NFC pins on this chip: need NFC-as-GPIO configured; avoid unless you know it is |

Pin numbers are the firmware's (RAK4631 `variant.h`); the IO1/IO3/IO6 numbers beyond that table come from RAK's docs, not the firmware file, so check them against your board before relying on them. Drive relays through a proper driver board; GPIO pins source only a few milliamps at 3.3 V.

**Limit what can be written.** In the firmware, `WRITE_GPIOS` applies to any pin in the message that `available_pins` allows, or to every pin if `allow_undefined_pin_access` is on. Prefer `available_pins` containing only the pin you wired. At the time of my check an open issue reported that the Python CLI could not set `available_pins` (use your client's Remote Hardware settings, or check that issue); if you must use `allow_undefined_pin_access`, anyone holding the `gpio` channel key could write pin 34.

A "solar relay" that is simply a repeater (router/repeater role) needs none of this: it forwards packets and has no pins involved.
