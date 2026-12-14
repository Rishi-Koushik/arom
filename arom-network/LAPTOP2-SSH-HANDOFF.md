# Handoff: set up this laptop (laptop 2) for SSH + the Backslash Zero host

> **For the Claude session running on laptop 2.** The user is testing a LAN storage project called Backslash Zero. **Laptop 1** (IP `192.168.29.96`) runs the coordinator server. **This laptop (laptop 2)** will be a storage "host". Laptop 1 will copy files here over SSH and start the host program remotely.
>
> **Your job:** make this laptop reachable by SSH from laptop 1, open the port the host program needs, and make sure Python 3.12 is installed. Then report back the details in §6. Don't change anything else on this machine.

---

## 1. Rules for you
- Every step below needs an **Administrator** PowerShell. If you aren't elevated, ask the user to open one; don't try to bypass UAC.
- **Only make the changes listed here:** the OpenSSH Server, two inbound firewall rules, and Python. No other settings, no other services, nothing else installed.
- **Never ask for, type or store the user's password.** SSH logins from laptop 1 are typed by the user there.
- §5 (key login) adds a standing login permission. **Ask the user first** and only do it if they say yes.
- If a step fails, stop and report the exact error. Don't improvise workarounds that weaken security (e.g. turning the firewall off).

## 2. Check the basics
```powershell
whoami
```
```powershell
ipconfig
```
```powershell
Test-Connection 192.168.29.96 -Count 2
```
- **`whoami`:** note the username, the part after `\`.
- **`ipconfig`:** note this laptop's **IPv4 address** on the Wi-Fi adapter.
- **`Test-Connection`:** laptop 1 must answer.
  - If it doesn't, both laptops aren't on the same network, or Wi-Fi isolates clients. Tell the user to put both on the same phone hotspot, then re-check.
  - Laptop 1 may also just block ping. That's fine if SSH works later.

## 3. Install and start the OpenSSH Server
```powershell
Get-WindowsCapability -Online -Name OpenSSH.Server*
```
```powershell
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
```
```powershell
Start-Service sshd; Set-Service sshd -StartupType Automatic; Get-Service sshd
```
- **`Get-WindowsCapability`:** if `State` is already `Installed`, skip the `Add-WindowsCapability` line.
- **`Get-Service sshd`** must show `Running`.
- **Firewall for SSH (port 22):** installing the server normally creates a rule named `OpenSSH-Server-In-TCP`. Check it:
  ```powershell
  Get-NetFirewallRule -Name OpenSSH-Server-In-TCP | Select-Object Name, Enabled, Profile
  ```
  If it's missing or disabled, create it:
  ```powershell
  New-NetFirewallRule -Name OpenSSH-Server-In-TCP -DisplayName "OpenSSH Server (sshd)" -Direction Inbound -Protocol TCP -LocalPort 22 -Action Allow -Profile Any
  ```

## 4. Open the port for the storage host, and check Python
The host program listens on TCP **9001**. Laptop 1 connects to it to store and check encrypted copies.
```powershell
New-NetFirewallRule -DisplayName "Backslash Zero host 9001" -Direction Inbound -Protocol TCP -LocalPort 9001 -Action Allow -Profile Any
```
```powershell
python --version
```
- `python --version` should print 3.12.x (3.11+ also works).
- If Python is missing, install it:
  ```powershell
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  ```
  Then **open a new PowerShell** and check `python --version` again. If `python` opens the Microsoft Store instead, tell the user to turn off the "App execution aliases" for python in Settings → Apps → Advanced app settings.
- **No pip packages are needed.** The host program is standard-library only.

## 5. (Optional; ask the user first) Let laptop 1 log in with its key instead of a password
This lets the user's Claude on laptop 1 run the host commands here without anyone typing a password. Laptop 1's **public** key:
```
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGJeivVBlWLx5/CXklMAa0Tef6K8gcdcoAtNQoLrJKlg claude-arch-repair
```
Check whether the user is an administrator:
```powershell
([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
```
- **If the user is an administrator** (Windows reads admin keys from a special file):
  ```powershell
  $k = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGJeivVBlWLx5/CXklMAa0Tef6K8gcdcoAtNQoLrJKlg claude-arch-repair"
  Add-Content -Path "$env:ProgramData\ssh\administrators_authorized_keys" -Value $k -Encoding ascii
  icacls "$env:ProgramData\ssh\administrators_authorized_keys" /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"
  ```
- **If the user is NOT an administrator:**
  ```powershell
  New-Item -ItemType Directory -Force "$env:USERPROFILE\.ssh" | Out-Null
  Add-Content -Path "$env:USERPROFILE\.ssh\authorized_keys" -Value $k -Encoding ascii
  ```
- **Then restart the SSH server:**
  ```powershell
  Restart-Service sshd
  ```
- **To undo later:** delete that line from the file, and run `Remove-NetFirewallRule -DisplayName "Backslash Zero host 9001"` (and `Stop-Service sshd` if SSH is no longer wanted).

## 6. Report back to the user (they'll pass it to laptop 1)
- **Username:** the `whoami` part after `\`
- **IPv4 address:** of this laptop
- **SSH server:** `sshd` is Running, and the port-22 firewall rule is enabled
- **Port 9001:** the firewall rule was created
- **Python:** the version
- **Key login (§5):** done / skipped
- **Network:** the network/hotspot name, and the `Test-Connection 192.168.29.96` result

**Laptop 1 then does the rest over SSH:**
- copies `bz-host-kit.zip`, unzips it to `C:\bz`
- starts the host:
  ```powershell
  python -m provider --coordinator http://192.168.29.96:8000 --port 9001 --data-dir data\laptop2 --name Laptop-2 --owner Friend --device laptop --capacity-gb 5 --schedule night --yes
  ```

**You don't need to run the project yourself.** If the user wants to run the host here by hand instead of over SSH, the same command works from `C:\bz` once the kit is unzipped there.
