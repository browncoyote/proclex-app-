# Proclex Panel (Android)

Kotlin WebView app. `app/src/main/assets/index.html` is **generated** from `../proclex.html` (validator + engine), `panel_src/meshtastic.js` (protobuf encoder) and `panel_src/panel.js` / `head.html` (UI): run `python3 tools/build_panel.py` from the repo root; CI fails if it is stale.

- `Ble.kt` is a minimal client for the Meshtastic firmware's Bluetooth service (write `ToRadio`, drain `FromRadio`). `MainActivity.Bridge` exposes `bleDevices / bleConnect / bleSend / bleClose` to the page.
- Pair the radio in Android Bluetooth settings first; disconnect the Meshtastic app while using the panel.
- No INTERNET permission, FLAG_SECURE, no backups. See the root README for the GPIO design and its security limits.

Build: Android Studio -> open `android/`, or `cd android && gradle assembleDebug` (Gradle 8.9, JDK 17). Debug-signed. **The Kotlin has not been run on a device by its author.**
