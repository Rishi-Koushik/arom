# Echidna's Source (host app)

Lend spare storage to the AROM network. One Tauri 2 codebase builds both:

- **Laptop (Windows):** `npx tauri build --no-bundle` → `src-tauri/target/release/echidnas-source.exe`. Runs the Python host agent (`python -m provider ... --advertise-host relay`) and can start it with Windows. While developing, `npm run build:fast` rebuilds much sooner after an edit → `src-tauri/target/dev-fast/echidnas-source.exe` (don't release that one).
- **Phone (Android):** `npx tauri android build --debug --apk --target aarch64`. The host runs natively in Kotlin (`src-tauri/gen/android/app/src/main/java/com/echidnassource/host/HostAgent.kt`, `HostService.kt`, `BootReceiver.kt`).

Hosts never need to be on the requester's Wi-Fi: they connect out to the network's server, which relays requests to them (CONTRACT-CHANGES #11 in the `arom-network` repo).

- Icon: generic placeholder `app-icon.svg`; all sizes in `src-tauri/icons` and the Android mipmaps from `npx tauri icon app-icon.svg`.
