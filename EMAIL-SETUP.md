# Turning on email verification (network owner)

Email verification is **off** by default. When you turn it on:
- Accounts made from then on must enter a code from their email before they can upload.
- Accounts that already exist keep working; AROM just reminds them to verify.
- The code only proves the address belongs to the person. It never resets a password or opens files.

Rules and endpoints: `CONTRACT-CHANGES.md` #7.

## 1. What you need
- **A mail account that allows SMTP sending.** A separate account just for the network is best, not your personal one.
- **Its SMTP settings,** from your mail provider's help pages. For example, Gmail uses `smtp.gmail.com`, port `587`, `starttls`, and an **app password** (Google account → Security → 2-Step Verification → App passwords). Your normal Google password won't work.
- **Internet on the coordinator laptop** whenever a code is sent. Checking a code needs no internet.

## 2. Add the settings to `config.json` (never the password)
Add this block to `D:\Claude\project1\config.json`, next to `"ai"`:

```json
"email": {
  "enabled": true,
  "smtp_host": "smtp.gmail.com",
  "smtp_port": 587,
  "security": "starttls",
  "from": "AROM <your-network-address@example.com>"
}
```

- **`security`:**
  - `starttls`: port 587.
  - `tls`: port 465.
  - `none`: only for a mail server on this same computer, with no login.
- **Certificates:** always checked. A mail relay on your LAN with its own certificate needs `"ca_file": "C:\\path\\relay-cert.pem"`.
- **Optional limits:** `code_ttl_min`, `resend_cooldown_s` and the hourly limits are listed in `CONTRACT.md` §3.

## 3. Set the login in the PowerShell window, then start
The username and password are read only from these environment variables. They're never written to a file or a log. The password prompt hides what you type, and `Read-Host` keeps it out of the PowerShell history.

```powershell
$env:BZ_SMTP_USER = Read-Host "SMTP username"
```

```powershell
$env:BZ_SMTP_PASSWORD = [Net.NetworkCredential]::new("", (Read-Host "SMTP password (app password)" -AsSecureString)).Password
```

```powershell
python run.py --lan --real
```

- **Check:** the coordinator's log shows `email verification: on (mail server set)`.
- **These variables last only for that PowerShell window.** Set them again after you close it.

## 4. Test it first without sending real email (test only)
`tests\smtp_sink.py` is a test mail server. It prints every email to its window and delivers nothing.

```powershell
python tests\smtp_sink.py --port 2525
```

1. In `config.json`, use `"smtp_host": "127.0.0.1"`, `"smtp_port": 2525`, `"security": "none"`, and leave `BZ_SMTP_USER` / `BZ_SMTP_PASSWORD` unset.
2. Sign up in AROM. The code appears in the test window.
3. **Don't run real accounts this way.** Anyone at that window can read every code, so it proves nothing about an address.

## 5. Without internet
- **Without internet, codes can't be sent.** New accounts get "Couldn't send the email" and stay unverified. There's no offline way around this, on purpose.
- **Accounts that are already verified keep working offline.** So do older accounts.
- **For an internet-off demo:** make and verify the accounts while internet is still on. Or leave email checks off.

## 6. Turning it off
1. Set `"enabled": false` (or delete the block).
2. Restart.

Uploads are no longer blocked, and nobody is locked out. Verified addresses stay recorded for next time.
