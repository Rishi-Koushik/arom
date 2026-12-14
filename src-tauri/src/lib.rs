mod backend;
/// Free and total bytes on the drive that holds `path` (Windows: drive letter; elsewhere: best effort).
/// The UI uses it to cap how much space a host can offer. Returns (free, total).
#[tauri::command]
fn disk_space(path: String) -> Result<(u64, u64), String> {
    disk::space(&path)
}

#[cfg(windows)]
mod disk {
    use std::os::windows::ffi::OsStrExt;
    #[link(name = "kernel32")]
    extern "system" {
        fn GetDiskFreeSpaceExW(dir: *const u16, avail: *mut u64, total: *mut u64, free: *mut u64) -> i32;
    }
    pub fn space(path: &str) -> Result<(u64, u64), String> {
        let root: String = path.chars().take(3).collect(); // e.g. "D:\"
        let w: Vec<u16> = std::ffi::OsStr::new(&root).encode_wide().chain(Some(0)).collect();
        let (mut a, mut t, mut f) = (0u64, 0u64, 0u64);
        let ok = unsafe { GetDiskFreeSpaceExW(w.as_ptr(), &mut a, &mut t, &mut f) };
        if ok == 0 { Err(format!("Couldn't read drive {root}")) } else { Ok((a, t)) }
    }
}

#[cfg(not(windows))]
mod disk {
    pub fn space(_path: &str) -> Result<(u64, u64), String> {
        Err("Drive size is only read on Windows in this prototype.".into())
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_notification::init())
        .invoke_handler(tauri::generate_handler![disk_space, backend::start_host_agent, backend::agent_identity, backend::agent_health, backend::agent_switch, backend::backend_alive, backend::backend_stop, backend::backend_log, backend::leave_network, backend::archive_identity, backend::set_autostart, backend::autostart_state])
        .run(tauri::generate_context!())
        .expect("error while running Echidna’s Source");
}
