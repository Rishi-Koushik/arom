//! Starts and stops the Backslash Zero Python backend for the apps, so nobody has to type console commands.
//! Shared file: edit in bz-app/src-tauri/src, then copy to bz-host/src-tauri/src.
//!
//! Safety rules:
//! - Only `python` is run, only on fixed entry points (`run.py` or `-m provider`) inside the chosen folder.
//! - Every value is checked and passed as its own argument. There is no shell, so nothing can be injected.
//! - The process runs with no console window. Its output goes to a log file the app can show.
//! - Stopping only kills a process tree whose image is python.exe, so a reused PID is never hit.

#![allow(dead_code)] // each app uses the commands for its own side

use std::fs::{self, OpenOptions};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

#[cfg(windows)]
use std::os::windows::process::CommandExt;
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

fn log_path(kind: &str) -> PathBuf {
    let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(std::env::temp_dir);
    let dir = base.join("EchidnasSource").join("logs");
    let _ = fs::create_dir_all(&dir);
    dir.join(format!("{kind}.log"))
}

/// The network folder (with the host agent) near this app: walking up from the app's own location, a folder
/// named `arom-network` (the GitHub repo's layout) or `Project1` (the original layout), or the folder itself.
fn find_project(must_have: &str) -> Option<PathBuf> {
    let mut starts = Vec::new();
    if let Ok(exe) = std::env::current_exe() {
        starts.push(exe);
    }
    if let Ok(cwd) = std::env::current_dir() {
        starts.push(cwd);
    }
    for start in starts {
        for dir in start.ancestors().skip(1) {
            for cand in [dir.join("arom-network"), dir.join("Project1"), dir.to_path_buf()] {
                if cand.join(must_have).is_file() {
                    return Some(cand);
                }
            }
        }
    }
    None
}

fn check_folder(project: &str, must_have: &str) -> Result<PathBuf, String> {
    let p = PathBuf::from(project.trim());
    if p.is_absolute() && p.join(must_have).is_file() {
        return Ok(p);
    }
    // The saved folder is from another PC (or the default): use the one that came with this app, if any.
    if let Some(found) = find_project(must_have) {
        return Ok(found);
    }
    if !p.is_absolute() {
        return Err("Use the full path of the network folder (arom-network in the repo), like D:\\arom\\arom-network".into());
    }
    Err(format!(
        "{} isn't the network folder (no {must_have} in it). Set the folder to arom-network inside the AROM repo, like D:\\arom\\arom-network.",
        p.display()
    ))
}

fn url_ok(u: &str) -> bool {
    let rest = u.strip_prefix("http://").or_else(|| u.strip_prefix("https://"));
    match rest {
        Some(r) => !r.is_empty() && r.len() < 200 && r.chars().all(|c| c.is_ascii_alphanumeric() || ".-:[]".contains(c)),
        None => false,
    }
}

fn spawn(kind: &str, dir: &Path, args: &[String]) -> Result<u32, String> { spawn_env(kind, dir, args, None) }

/// `secret_env`: one environment variable for the child only (the network key). Env, not an argument, so it never
/// shows in the process list, and it isn't written anywhere.
fn spawn_env(kind: &str, dir: &Path, args: &[String], secret_env: Option<(&str, &str)>) -> Result<u32, String> {
    let log = log_path(kind);
    let out = OpenOptions::new().create(true).write(true).truncate(true).open(&log).map_err(|e| e.to_string())?;
    let err = out.try_clone().map_err(|e| e.to_string())?;
    let mut cmd = Command::new("python");
    cmd.args(args).current_dir(dir).stdin(Stdio::null()).stdout(out).stderr(err).env("PYTHONUNBUFFERED", "1");
    cmd.env_remove("BZ_NETWORK_KEY");
    if let Some((k, v)) = secret_env { cmd.env(k, v); }
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    let child = cmd.spawn().map_err(|e| {
        if e.kind() == std::io::ErrorKind::NotFound {
            "Python wasn't found. Install Python 3.12 and tick “Add python.exe to PATH”.".to_string()
        } else {
            e.to_string()
        }
    })?;
    Ok(child.id()) // the process keeps running after the app closes; reopening the app finds it again
}

/// The network (coordinator) on this laptop: `python run.py --lan --no-browser`,
/// or with `demo_hosts` 1–9, `python run.py --providers N --no-browser` (a whole demo on one laptop).
#[tauri::command]
pub fn start_network(project: String, demo_hosts: u8) -> Result<u32, String> {
    let dir = check_folder(&project, "run.py")?;
    let mut args = vec!["run.py".to_string(), "--no-browser".to_string()];
    if demo_hosts == 0 {
        args.push("--lan".into());
    } else if demo_hosts <= 9 {
        args.extend(["--providers".into(), demo_hosts.to_string()]);
    } else {
        return Err("Demo hosts must be 0 to 9.".into());
    }
    spawn("network", &dir, &args)
}

/// Who the host agent in a storage folder is (from its provider.json), without the secret token.
#[derive(serde::Serialize)]
pub struct AgentIdentity { provider_id: String, port: u16, coordinator: String, name: String, owner_name: String,
                          capacity_bytes: u64, schedule: serde_json::Value }

/// The agent's provider.json in a storage folder, with a precise reason when it can't be read.
fn identity_file(data_dir: &str) -> Result<serde_json::Value, String> {
    let p = PathBuf::from(data_dir.trim());
    if !p.is_absolute() { return Err(format!("“{}” isn't a full folder path.", data_dir.trim())); }
    let f = p.join("provider.json");
    let text = fs::read_to_string(&f).map_err(|e| format!("Can't read {}: {e}", f.display()))?;
    let text = text.trim_start_matches('\u{feff}'); // tolerate a BOM left by an editor
    serde_json::from_str(text).map_err(|e| format!("{} isn't valid JSON: {e}", f.display()))
}

fn read_identity(data_dir: &str) -> Option<AgentIdentity> {
    let v = identity_file(data_dir).ok()?;
    let s = |k: &str| v.get(k).and_then(|x| x.as_str()).unwrap_or("").to_string();
    let port = v.get("port").and_then(|x| x.as_u64())
        .or_else(|| s("url").rsplit(':').next().and_then(|x| x.parse().ok()))
        .unwrap_or(9001) as u16;
    let id = s("provider_id");
    if id.is_empty() { return None; }
    Some(AgentIdentity { provider_id: id, port, coordinator: s("coordinator"), name: s("name"), owner_name: s("owner_name"),
                         capacity_bytes: v.get("capacity_bytes").and_then(|x| x.as_u64()).unwrap_or(0),
                         schedule: v.get("schedule").cloned().unwrap_or(serde_json::Value::Null) })
}

/// The host already registered from this storage folder, if any. The app uses it to restart the same host on open.
#[tauri::command]
pub fn agent_identity(data_dir: String) -> Option<AgentIdentity> { read_identity(&data_dir) }

/// The host agent on this device: `python -m provider ...` with the choices made in the host app.
/// `expect_id`: when restarting a known host, the folder must already hold that host, so a wrong folder
/// can never register a second host by accident.
/// `advertise_host` "relay" (what the app sends): the agent reaches the network through its relay
/// (CONTRACT-CHANGES #11), so it hosts from any Wi-Fi. `network_key`: only needed the first time a device joins;
/// passed to the agent as env BZ_NETWORK_KEY and nowhere else.
#[tauri::command]
#[allow(clippy::too_many_arguments)]
pub fn start_host_agent(project: String, coordinator: String, port: u16, data_dir: String, name: String, owner: String,
                        device: String, capacity_gb: f64, schedule: String, advertise_host: Option<String>,
                        expect_id: Option<String>, network_key: Option<String>) -> Result<u32, String> {
    if let Some(want) = expect_id.filter(|s| !s.is_empty()) {
        match read_identity(&data_dir) {
            Some(i) if i.provider_id == want => {}
            Some(i) => return Err(format!("{} holds a different host ({}), not this one. Check Space → Storage location.", data_dir.trim(), &i.provider_id[..8.min(i.provider_id.len())])),
            None => return Err(format!("{} doesn't hold this host's files ({}). Check Space → Storage location.", data_dir.trim(),
                identity_file(&data_dir).err().unwrap_or_else(|| "provider.json has no provider_id".into()))),
        }
    }
    let dir = check_folder(&project, "provider/__main__.py")?;
    if !url_ok(&coordinator) { return Err("The network address should look like http://192.168.1.20:8000".into()); }
    if port < 1024 { return Err("Pick an agent port of 1024 or more.".into()); }
    if !PathBuf::from(data_dir.trim()).is_absolute() { return Err("The storage folder must be a full path, like D:\\BZ".into()); }
    let name = name.trim();
    if name.is_empty() || name.chars().count() > 40 { return Err("The device name must be 1 to 40 characters.".into()); }
    if !["laptop", "desktop", "phone", "server"].contains(&device.as_str()) { return Err("Unknown device type.".into()); }
    if !(capacity_gb > 0.0 && capacity_gb <= 100_000.0) { return Err("Space offered must be more than 0 GB.".into()); }
    let schedule = schedule.trim();
    let preset = !schedule.is_empty() && schedule.len() <= 20 && schedule.chars().all(|c| c.is_ascii_lowercase());
    if !(preset || (schedule.starts_with('{') && schedule.len() <= 8000)) { return Err("Unknown hours.".into()); }
    let mut args: Vec<String> = vec![
        "-m".into(), "provider".into(), "--coordinator".into(), coordinator, "--port".into(), port.to_string(),
        "--data-dir".into(), data_dir.trim().into(), "--name".into(), name.into(), "--device".into(), device,
        "--capacity-gb".into(), format!("{capacity_gb}"), "--schedule".into(), schedule.into(), "--yes".into(),
    ];
    let owner = owner.trim();
    if !owner.is_empty() && owner.chars().count() <= 64 { args.extend(["--owner".into(), owner.into()]); }
    if let Some(ip) = advertise_host.map(|s| s.trim().to_string()).filter(|s| !s.is_empty()) {
        if ip.len() > 64 || !ip.chars().all(|c| c.is_ascii_alphanumeric() || ".-:".contains(c)) {
            return Err("The advertised address should be an IP like 192.168.1.20".into());
        }
        args.extend(["--advertise-host".into(), ip]);
    }
    let key = network_key.map(|k| k.trim().to_string()).filter(|k| !k.is_empty());
    if let Some(k) = &key {
        if k.len() > 256 || k.chars().any(|c| c.is_control()) { return Err("That network key doesn't look right.".into()); }
    }
    spawn_env("host-agent", &dir, &args, key.as_deref().map(|k| ("BZ_NETWORK_KEY", k)))
}

/// Leave the network properly: `python -m provider --data-dir <folder> --exit`. The network then copies this
/// host's pieces to other hosts (the running agent keeps answering while it does) and removes them here.
#[tauri::command]
pub async fn leave_network(project: String, data_dir: String) -> Result<String, String> {
    let dir = check_folder(&project, "provider/__main__.py")?;
    let data = data_dir.trim().to_string();
    if read_identity(&data).is_none() { return Err(format!("{data} doesn't hold a host, so there's nothing to leave.")); }
    tauri::async_runtime::spawn_blocking(move || {
        let mut cmd = Command::new("python");
        cmd.args(["-m", "provider", "--data-dir", data.as_str(), "--exit"]).current_dir(&dir)
            .stdin(Stdio::null()).env("PYTHONUNBUFFERED", "1").env_remove("BZ_NETWORK_KEY");
        #[cfg(windows)]
        cmd.creation_flags(CREATE_NO_WINDOW);
        let out = cmd.output().map_err(|e| e.to_string())?;
        let text = format!("{}{}", String::from_utf8_lossy(&out.stdout), String::from_utf8_lossy(&out.stderr));
        let text = text.trim().to_string();
        if out.status.success() && text.contains("Leaving the network") { Ok(text) }
        else if text.is_empty() { Err("The exit command failed.".into()) }
        else { Err(text) }
    }).await.map_err(|e| e.to_string())?
}

/// After leaving: keep the old identity as provider-left-<id>.json, so the folder can join again as a new host
/// and a restart can never bring the old (exited) host back.
#[tauri::command]
pub fn archive_identity(data_dir: String) -> Result<(), String> {
    let id = read_identity(&data_dir).ok_or("That folder doesn't hold a host.")?;
    let p = PathBuf::from(data_dir.trim());
    let to = p.join(format!("provider-left-{}.json", &id.provider_id[..8.min(id.provider_id.len())]));
    fs::rename(p.join("provider.json"), to).map_err(|e| e.to_string())?;
    // The network has released every piece (the app only gets here once it says the host left), so the locked
    // copies left in the folder are just used space. A copy still arriving when the host left can miss the
    // network's delete. Only the agent's own files are removed: <32 hex>.bz1 / .leaves / .read (and .bz1.tmp).
    if let Ok(rd) = fs::read_dir(p.join("replicas")) {
        for e in rd.flatten() {
            let name = e.file_name().to_string_lossy().to_string();
            let (stem, ext) = name.split_once('.').unwrap_or((name.as_str(), ""));
            let ours = stem.len() == 32 && stem.chars().all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
                && ["bz1", "leaves", "read", "bz1.tmp"].contains(&ext);
            if ours && e.path().is_file() { let _ = fs::remove_file(e.path()); }
        }
    }
    Ok(())
}

/* ---------- talking to the agent on this device ----------
   Done from Rust, not the webview: no CORS needed (an older agent without CORS headers still shows up),
   and the provider token never reaches JavaScript. Only loopback agents are allowed, so the token can't
   be sent to another machine. */

fn loopback_port(agent: &str) -> Result<u16, String> {
    let rest = agent.trim().trim_end_matches('/').strip_prefix("http://")
        .ok_or("The agent address should look like http://127.0.0.1:9002")?;
    let (host, port) = rest.rsplit_once(':').ok_or("The agent address needs a port, like http://127.0.0.1:9002")?;
    if host != "127.0.0.1" && host != "localhost" { return Err("Only an agent on this device (127.0.0.1) can be controlled from here.".into()); }
    port.parse::<u16>().ok().filter(|p| *p >= 1024).ok_or_else(|| "The agent port should be 1024 or more.".into())
}

/// One small HTTP/1.1 request to 127.0.0.1:port. Returns (status, body).
fn http_local(port: u16, method: &str, path: &str, token: Option<&str>) -> Result<(u16, String), String> {
    use std::io::{Read, Write};
    use std::net::{SocketAddr, TcpStream};
    use std::time::Duration;
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let mut s = TcpStream::connect_timeout(&addr, Duration::from_millis(800)).map_err(|e| format!("Nothing answered on port {port} ({e})."))?;
    let _ = s.set_read_timeout(Some(Duration::from_secs(4)));
    let _ = s.set_write_timeout(Some(Duration::from_secs(4)));
    let auth = token.map(|t| format!("X-Provider-Token: {t}\r\n")).unwrap_or_default();
    let req = format!("{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nConnection: close\r\nContent-Length: 0\r\n{auth}\r\n");
    s.write_all(req.as_bytes()).map_err(|e| e.to_string())?;
    let mut buf = Vec::new();
    s.take(1 << 20).read_to_end(&mut buf).map_err(|e| e.to_string())?;
    let text = String::from_utf8_lossy(&buf);
    let (head, body) = text.split_once("\r\n\r\n").ok_or("The agent sent an incomplete reply.")?;
    let code = head.split_whitespace().nth(1).and_then(|c| c.parse().ok()).ok_or("The agent sent an unreadable reply.")?;
    Ok((code, body.to_string()))
}

/// The agent's own /health (on, scheduled_online, forced, replicas, used_bytes, ...).
#[tauri::command]
pub async fn agent_health(agent: String) -> Result<serde_json::Value, String> {
    let port = loopback_port(&agent)?;
    tauri::async_runtime::spawn_blocking(move || {
        let (code, body) = http_local(port, "GET", "/health", None)?;
        if code != 200 { return Err(format!("The agent answered HTTP {code}.")); }
        serde_json::from_str(&body).map_err(|e| format!("The agent's /health isn't JSON: {e}"))
    }).await.map_err(|e| e.to_string())?
}

/// Turn the agent on or off (POST /demo/online | /demo/offline) with the token from provider.json in the
/// storage folder. The folder's host must be the agent's host, so the token only ever goes to its own agent.
#[tauri::command]
pub async fn agent_switch(agent: String, data_dir: String, on: bool) -> Result<serde_json::Value, String> {
    let port = loopback_port(&agent)?;
    tauri::async_runtime::spawn_blocking(move || {
        let ident = identity_file(&data_dir).map_err(|e| format!("Can't find this host's key: {e} Check Space → Storage location."))?;
        let token = ident.get("provider_token").and_then(|x| x.as_str()).filter(|t| !t.is_empty())
            .ok_or("provider.json has no provider_token.")?.to_string();
        if token.chars().any(|c| c.is_control()) { return Err("provider.json has an unusable token.".into()); }
        let want = ident.get("provider_id").and_then(|x| x.as_str()).unwrap_or("").to_string();
        let (code, body) = http_local(port, "GET", "/health", None)?;
        let got = if code == 200 { serde_json::from_str::<serde_json::Value>(&body).ok()
            .and_then(|v| v.get("provider_id").and_then(|x| x.as_str()).map(String::from)).unwrap_or_default() } else { String::new() };
        if got.is_empty() || got != want {
            return Err(format!("The storage folder holds host {} but the agent on port {port} is host {}. Check Space → Storage location.",
                &want[..8.min(want.len())], if got.is_empty() { "unknown" } else { &got[..8.min(got.len())] }));
        }
        let (code, body) = http_local(port, "POST", if on { "/demo/online" } else { "/demo/offline" }, Some(&token))?;
        match code {
            200 => serde_json::from_str(&body).map_err(|e| e.to_string()),
            401 => Err("The agent refused this host's key (provider.json doesn't match the running agent).".into()),
            _ => Err(format!("The agent answered HTTP {code}.")),
        }
    }).await.map_err(|e| e.to_string())?
}

/// Is this PID still a running python.exe?
fn is_python(pid: u32) -> bool {
    let mut cmd = Command::new("tasklist");
    cmd.args(["/FI", &format!("PID eq {pid}"), "/FO", "CSV", "/NH"]);
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    cmd.output().map(|o| String::from_utf8_lossy(&o.stdout).to_lowercase().contains("\"python")).unwrap_or(false)
}

#[tauri::command]
pub fn backend_alive(pid: u32) -> bool { pid != 0 && is_python(pid) }

/// Stop a backend this app started (and everything it started, e.g. run.py's demo hosts).
#[tauri::command]
pub fn backend_stop(pid: u32) -> Result<(), String> {
    if !backend_alive(pid) { return Ok(()); }
    let mut cmd = Command::new("taskkill");
    cmd.args(["/PID", &pid.to_string(), "/T", "/F"]);
    #[cfg(windows)]
    cmd.creation_flags(CREATE_NO_WINDOW);
    let o = cmd.output().map_err(|e| e.to_string())?;
    if o.status.success() { Ok(()) } else { Err(String::from_utf8_lossy(&o.stderr).trim().to_string()) }
}

/// The last lines a backend printed, to show why it stopped.
#[tauri::command]
pub fn backend_log(kind: String) -> String {
    if kind != "network" && kind != "host-agent" { return String::new(); }
    let text = fs::read_to_string(log_path(&kind)).unwrap_or_default();
    let lines: Vec<&str> = text.lines().collect();
    lines[lines.len().saturating_sub(30)..].join("\n")
}


// ------------------------------------------------------------------ start hosting at Windows sign-in
/// The script in the user's Startup folder that starts this device's host agent (hidden) when they sign in.
/// Only the storage folder is passed: the agent reads its network, port and identity from provider.json there,
/// so no key or token is in the script.
fn startup_script() -> Option<PathBuf> {
    std::env::var_os("APPDATA").map(|a| PathBuf::from(a)
        .join("Microsoft").join("Windows").join("Start Menu").join("Programs").join("Startup")
        .join("Echidna's Source hosting.vbs"))
}

/// Turn "start hosting when Windows starts" on or off. On needs a storage folder that already holds a host.
#[tauri::command]
pub fn set_autostart(enable: bool, project: String, data_dir: String) -> Result<bool, String> {
    let f = startup_script().ok_or("Windows has no Startup folder for this user.")?;
    if !enable {
        if f.exists() { fs::remove_file(&f).map_err(|e| e.to_string())?; }
        return Ok(false);
    }
    let dir = check_folder(&project, "provider/__main__.py")?;
    let data = data_dir.trim();
    if !PathBuf::from(data).is_absolute() { return Err("The storage folder must be a full path.".into()); }
    if read_identity(data).is_none() { return Err("This storage folder doesn't hold a host yet.".into()); }
    let (d, p) = (data.to_string(), dir.display().to_string());
    if d.contains('"') || p.contains('"') || d.contains('\n') || p.contains('\n') { return Err("Folder names with quotes can't be used.".into()); }
    let script = format!(
        "' Echidna's Source: starts hosting when you sign in to Windows. Turn it off in the app (Account).\r\n\
         Set sh = CreateObject(\"WScript.Shell\")\r\n\
         sh.CurrentDirectory = \"{p}\"\r\n\
         sh.Run \"python -m provider --data-dir \"\"{d}\"\" --advertise-host relay\", 0, False\r\n");
    if let Some(parent) = f.parent() { fs::create_dir_all(parent).map_err(|e| e.to_string())?; }
    fs::write(&f, script).map_err(|e| e.to_string())?;
    Ok(true)
}

#[tauri::command]
pub fn autostart_state() -> bool { startup_script().map(|f| f.exists()).unwrap_or(false) }

#[cfg(test)]
mod folder_tests {
    use super::check_folder;

    #[test]
    fn a_folder_from_another_pc_falls_back_to_the_one_near_the_app() {
        let p = check_folder("Z:\\not\\here", "provider/__main__.py").expect("found the network folder");
        assert!(p.join("provider/__main__.py").is_file(), "{}", p.display());
    }

    #[test]
    fn a_relative_path_still_falls_back() {
        assert!(check_folder("Project1", "provider/__main__.py").is_ok());
    }
}
