# AROM (Backslash Zero)

Store files on spare space lent by people's own laptops and phones. Files are encrypted on the sender's device; hosts only ever hold encrypted pieces. Hosts and requesters don't need to share a Wi-Fi: everything goes through the network's server on the internet.

## Idea

### The problem

Most laptops and phones have spare disk space that sits empty, while people pay every month for cloud storage in fixed plans: if you need 1.2 TB, you pay for 2 TB. Cloud storage is also run by a few big companies, who hold your files in a form they can read.

**AROM turns that idle space into a storage network.** People who need storage keep their files on other people's spare space. The files are locked on their own device first, so the people lending the space can never read them.

### Three groups

| Group | Who | What they do |
|---|---|---|
| **A: users** (Clear Sky app) | People who need storage | Upload, download and share their files |
| **B: hosts** (Echidna's Source app) | People with spare space on a laptop or phone | Lend some of that space and keep the app running |
| **C: the network** (the server in `arom-network/`) | Us | Decides where each file goes, checks that hosts still have what they hold, repairs what is lost, and relays traffic |

A and B are strangers to each other. Nobody has to trust anybody: the design assumes a host may switch off, lose data or even try to cheat, and handles each case.

### How a file travels

```
User's device:  compress → encrypt (AES-256-GCM; the key comes from the user's password and never leaves the device)
      │  upload (only ciphertext leaves the device)
      ▼
Network server: checks the encrypted file, builds a Merkle tree of it, picks a host that is online now
      │  sends the file over the host's open connection
      ▼
Host device:    stores the ciphertext. It can't open it; without the user's key it is random bytes.

Later:          the user asks for the file → the server fetches it from a host holding it
                → checks its hash → the user's device decrypts it
```

- **Compress before encrypting:** encrypted data doesn't compress.
- **File names are encrypted too.** The server knows a file's size and where it is stored, but not its name or contents.
- **Share links** (`#/share/...`) put the file's key after the `#` in the link, a part that browsers never send to the server. Only someone holding the link can open the file, and the owner can turn every link off.

### Trust without trusting the hosts

A host owns its hardware. It could copy the folder, delete it or change it, and no app can stop that. So instead of trusting hosts, the network **checks them all the time**:

1. **Encryption** means a host that copies a file gets nothing readable.
2. **Spot-checks (proof of storage).** When a file is stored, the server keeps the root of a Merkle tree built from the file's blocks. Every few seconds it asks a host for a few random blocks plus their Merkle proofs. Only a host that still holds the exact file can answer. A missing or changed file fails at once.
3. **Reputation.** New hosts start on a trial ("vetting") and get trusted once they pass their checks. Hosts that fail checks lose reputation and can be suspended.
4. **Self-healing.** If a copy is lost or corrupted, the network rebuilds it from a good copy onto another host, with no action from the user.
5. **Signed receipts.** Each user gets a signed storage receipt per file, and a "verify my files now" button that runs the checks on demand.

### Usage hours, not "always on"

Personal devices aren't servers: a laptop sleeps at night, an office PC is off on weekends. The original design asks each host **when the device is usually on** (presets such as morning, evening or night shift, office hours or always on, custom hours, or plain words that AI turns into a schedule).

- **Being off on schedule is never punished.** The network only spot-checks a host during its own hours, and only raises an alarm when a device that *should* be on isn't.
- **Placement uses the hours.** In the 3-copy design, each file goes to 3 devices whose hours **together cover all 24 hours**, so at any time at least one is on. Losing any 2 devices still loses nothing.
- **A device that never comes back** is detected (after 12 hours away by default), and its copies are rebuilt elsewhere.

### Working across the internet

People's devices sit behind home routers and mobile carriers, which block incoming connections. So **hosts connect out** to the network's server (on Oracle Cloud) and keep that connection open. Uploads, downloads and checks travel down it. A host can be on any Wi-Fi or on mobile data, with no port forwarding, and doesn't need to share a network with anyone.

An **always-on cloud host** stands by. It takes a file only when no person's device is online, and hands the file back to a laptop or phone as soon as one is.

### Money (designed, switched off for now)

- **Users pay per GB actually stored per month,** instead of fixed plans, so heavy users and backups pay only for what they use.
- **Hosts earn per GB-hour of *verified* storage.** Hours a device is off on its schedule still count; unexpected outages and failed checks don't.
- **New hosts' pay is partly held back.** They get it when they leave properly, and lose it if they cheat.
- **The network keeps the margin.**

Billing is off in the current apps.

### Where it is today

- **Live on the internet:** an Oracle Cloud server, with hosts on a Windows laptop and an Android phone on different networks.
- **Live settings:**
  - one copy per file, placed on whichever host is online;
  - people's devices first, the cloud host only as a fallback.
- **The 3-copy, 24-hour-coverage mode** is still in the code and is a config change away (`"replicas": 3`, `"dynamic_placement": false`).
- **Background and history:**
  - `arom-network/SCOPE.md` lists what the prototype can and can't do.
  - `arom-network/CONTRACT-CHANGES.md` records every design change since.

## What's in this repo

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
