# AROM (Backslash Zero)

Store files on spare space lent by people's own laptops and phones. Files are encrypted on the sender's device; hosts only ever hold encrypted pieces. Hosts and requesters don't need to share a Wi-Fi: everything goes through the network's server on the internet.

| Part | Where | Builds |
|---|---|---|
| **Admin / network server** | [`arom-network/`](arom-network) | Coordinator (FastAPI), admin tool (`python -m coordinator.admin`), laptop host agent (`provider/`), tests, Oracle deploy scripts, the contract and docs |
| **Requester, laptop** (Clear Sky) | [`clear-sky/`](clear-sky) | `npx tauri build --no-bundle` (Windows) |
| **Requester, phone** (Clear Sky) | [`clear-sky/`](clear-sky) | `npx tauri android build --debug --apk --target aarch64` |
| **Host, laptop** (Echidna's Source) | [`echidnas-source/`](echidnas-source) | `npx tauri build --no-bundle` (Windows; runs the Python host agent) |
| **Host, phone** (Echidna's Source) | [`echidnas-source/`](echidnas-source) | `npx tauri android build --debug --apk --target aarch64` (native Kotlin host) |

How hosting works on the live network (see `arom-network/CONTRACT-CHANGES.md`):

- **One copy per file, placed on whichever host is online** (#14).
- **People's devices first.** The always-on VPS host `arom-host-1` is a standby: it is used only when no other host is available (#12), and its copies move back to a laptop or phone as soon as one is online.
- **Hosts connect out to the server, which relays requests to them** (#11), so no open ports and no same-LAN requirement.

Start with `arom-network/SUPREME-README.md`. The app icons are generic placeholders for now.

Contributors: [Rishi Koushik](https://github.com/Rishi-Koushik) and [VinDo20](https://github.com/VinDo20), with Claude (Anthropic) as co-author on commits.
