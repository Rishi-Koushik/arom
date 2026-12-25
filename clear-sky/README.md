# Clear Sky

One desktop app with both sides of the AROM network (the public network on Oracle Cloud, `https://129-203-105-94.sslip.io`):

| Side | Folder | Was |
|---|---|---|
| **Store files** (requester) | `src\` | AROM (`D:\Claude\bz-app\src`) |
| **Lend space** (host) | `src\host\` | AROM Host (`D:\Claude\bz-host\src`) |

Switch sides from the sidebar (**Clear Sky → Lend space / Store files**) or from the welcome screen (**Lend space instead / Store files instead**). Both sides share the theme, texture and network address; each keeps its own account (`bz-req` / `bz-host` in local storage).

## What changed from the AROM apps
- Name and logo: every visible "AROM" / "AROM Host" reads "Clear Sky"; the `\0` logo is the picture (`src\logo.png`, `src\host\logo.png`). `window.AROMBio` (phone fingerprint bridge) keeps its name. Mail and pages the network itself sends still say AROM.
- Icon: generic placeholder `app-icon.svg` (cloud); all sizes in `src-tauri\icons` and the Android mipmaps from `npx tauri icon app-icon.svg`.
- Rust: one `lib.rs` with every command of both apps (`check_domain`, `disk_space`, network and host-agent start/stop, DPAPI sign-in seal, Local files). Same packages as the AROM apps, nothing new.
- Own identity and folders, so it never touches AROM's: identifier `com.clearsky.app`; sign-in seal and logs under `%LOCALAPPDATA%\ClearSky`; downloads default to `%USERPROFILE%\Clear Sky\<account>`.
- `clearsky.css` (both folders): picture logo and the switch links.

## Build
```powershell
cd D:\Claude\clear-sky
npx tauri build --no-bundle
```
Output: `src-tauri\target\release\clear-sky.exe`.

While developing, `npm run build:fast` rebuilds much sooner after an edit (no link-time optimisation). Output: `src-tauri\target\dev-fast\clear-sky.exe`. Don't release that one.

## Known
- Switching sides reloads the page, so Store files asks for your password again unless **Stay signed in** is on.
- Desktop only for now. The phone keeps the AROM app.
- The icon is from a 296 × 252 picture, so large sizes are soft. The picture carries an artist's handle: fine for your own use; ask the artist before publishing the app.
