//! "Local": the folder on this laptop where AROM saves what you download, one folder per account.
//!
//! - Default: `%USERPROFILE%\AROM\<account>`. The app can pass another root folder; the account folder goes inside it.
//! - Only plain file names inside that folder are accepted, never paths, so nothing outside it can be touched.
//! - Open / Open with / Properties use the Windows shell (ShellExecuteExW). Copy puts the file itself on the
//!   clipboard (CF_HDROP) so it pastes in Explorer. Delete goes to the Recycle Bin. Plain FFI, no extra crates.

use std::fs;
use std::path::{Path, PathBuf};

fn safe_account(a: &str) -> Result<String, String> {
    let a = a.trim().to_lowercase();
    if a.is_empty() || a.len() > 120 { return Err("No account is signed in.".into()); }
    let s: String = a.chars().map(|c| if c.is_ascii_alphanumeric() || "._@-".contains(c) { c } else { '_' }).collect();
    // "." or ".." would point the Local folder at its parent.
    if s.chars().all(|c| c == '.') { return Err("No account is signed in.".into()); }
    Ok(s)
}

fn dir_for(account: &str, root: Option<String>) -> Result<PathBuf, String> {
    let base = match root.map(|r| r.trim().to_string()).filter(|r| !r.is_empty()) {
        Some(r) => {
            let p = PathBuf::from(&r);
            if !p.is_absolute() { return Err("Use a full folder path, like D:\\Clear Sky".into()); }
            p
        }
        None => std::env::var_os("USERPROFILE").map(PathBuf::from).ok_or("Can't find your user folder.")?.join("Clear Sky"),
    };
    let d = base.join(safe_account(account)?);
    fs::create_dir_all(&d).map_err(|e| format!("Can't create {}: {e}", d.display()))?;
    Ok(d)
}

fn name_ok(n: &str) -> bool {
    !n.is_empty() && n.len() <= 240 && n != "." && n != ".."
        && !n.chars().any(|c| c < ' ' || "\\/:*?\"<>|".contains(c))
}

fn file_in(account: &str, root: Option<String>, name: &str) -> Result<PathBuf, String> {
    if !name_ok(name) { return Err("Bad file name.".into()); }
    let p = dir_for(account, root)?.join(name);
    if !p.is_file() { return Err("That file isn't in your Local folder any more.".into()); }
    Ok(p)
}

/// Make a name safe for Windows and unique in the folder: "photo.jpg", then "photo (1).jpg", ...
fn free_name(dir: &Path, wanted: &str) -> String {
    let mut n: String = wanted.chars().map(|c| if c < ' ' || "\\/:*?\"<>|".contains(c) { '_' } else { c }).collect();
    n = n.trim().trim_end_matches('.').to_string();
    if n.is_empty() || n == "." || n == ".." { n = "download".into(); }
    if n.chars().count() > 200 { n = n.chars().take(200).collect(); }
    // Windows can't create CON, NUL, COM1... with or without an extension: prefix them.
    let stem_up = n.split('.').next().unwrap_or("").trim_end().to_ascii_uppercase();
    let reserved = matches!(stem_up.as_str(), "CON" | "PRN" | "AUX" | "NUL")
        || ((stem_up.starts_with("COM") || stem_up.starts_with("LPT")) && stem_up.len() == 4
            && stem_up.as_bytes()[3].is_ascii_digit() && stem_up.as_bytes()[3] != b'0');
    if reserved { n = format!("_{n}"); }
    if !dir.join(&n).exists() { return n; }
    let (stem, ext) = match n.rfind('.') { Some(i) if i > 0 => (n[..i].to_string(), n[i..].to_string()), _ => (n.clone(), String::new()) };
    (1..10_000).map(|i| format!("{stem} ({i}){ext}")).find(|c| !dir.join(c).exists()).unwrap_or(n)
}

fn pct_decode(s: &str) -> String {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' && i + 2 < b.len() {
            if let Ok(v) = u8::from_str_radix(&s[i + 1..i + 3], 16) { out.push(v); i += 3; continue; }
        }
        out.push(b[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

#[derive(serde::Serialize)]
pub struct LocalFile { name: String, size: u64, modified: u64 }

#[tauri::command]
pub fn local_dir(account: String, root: Option<String>) -> Result<String, String> {
    Ok(dir_for(&account, root)?.display().to_string())
}

#[tauri::command]
pub fn local_list(account: String, root: Option<String>) -> Result<Vec<LocalFile>, String> {
    let d = dir_for(&account, root)?;
    let mut v = Vec::new();
    for e in fs::read_dir(&d).map_err(|e| e.to_string())?.flatten() {
        let Ok(m) = e.metadata() else { continue };
        if !m.is_file() { continue; }
        let modified = m.modified().ok().and_then(|t| t.duration_since(std::time::UNIX_EPOCH).ok()).map(|d| d.as_millis() as u64).unwrap_or(0);
        v.push(LocalFile { name: e.file_name().to_string_lossy().into_owned(), size: m.len(), modified });
    }
    Ok(v)
}

/// The file's bytes come as the raw request body (no JSON), the rest as headers:
/// `x-account`, `x-name` and `x-root` (percent-encoded). Returns the name it was saved as.
#[tauri::command]
pub fn local_save(request: tauri::ipc::Request<'_>) -> Result<String, String> {
    let h = |k: &str| request.headers().get(k).and_then(|v| v.to_str().ok()).map(pct_decode);
    let account = h("x-account").ok_or("No account.")?;
    let root = h("x-root").filter(|r| !r.is_empty());
    let wanted = h("x-name").unwrap_or_else(|| "download".into());
    let tauri::ipc::InvokeBody::Raw(bytes) = request.body() else { return Err("Expected the file's bytes.".into()) };
    let d = dir_for(&account, root)?;
    let name = free_name(&d, &wanted);
    let tmp = d.join(format!(".{name}.part"));
    fs::write(&tmp, bytes).map_err(|e| e.to_string())?;
    fs::rename(&tmp, d.join(&name)).map_err(|e| { let _ = fs::remove_file(&tmp); e.to_string() })?;
    Ok(name)
}

/// The file's bytes, for "Upload to AROM". Returned raw (an ArrayBuffer in JS), not as JSON.
#[tauri::command]
pub fn local_read(account: String, root: Option<String>, name: String) -> Result<tauri::ipc::Response, String> {
    let p = file_in(&account, root, &name)?;
    fs::read(p).map(tauri::ipc::Response::new).map_err(|e| e.to_string())
}

/// open · openas (Open with) · properties · folder (show in Explorer) · copy (the file, for pasting) · delete (to Recycle Bin)
#[tauri::command]
pub fn local_action(account: String, root: Option<String>, name: Option<String>, action: String) -> Result<(), String> {
    if action == "opendir" { return win::explorer(&dir_for(&account, root)?, false); }
    let p = file_in(&account, root, name.as_deref().unwrap_or(""))?;
    match action.as_str() {
        "open" => win::shell(&p, "open"),
        "openas" => win::shell(&p, "openas"),
        "properties" => win::shell(&p, "properties"),
        "folder" => win::explorer(&p, true),
        "copy" => win::copy_file(&p),
        "delete" => win::recycle(&p),
        _ => Err("Unknown action.".into()),
    }
}

#[cfg(windows)]
mod win {
    use std::ffi::c_void;
    use std::os::windows::ffi::OsStrExt;
    use std::os::windows::process::CommandExt;
    use std::path::Path;
    use std::ptr::{null, null_mut};

    fn wide(s: &std::ffi::OsStr) -> Vec<u16> { s.encode_wide().chain(Some(0)).collect() }

    #[repr(C)]
    struct ShellExecuteInfoW {
        cb_size: u32, f_mask: u32, hwnd: *mut c_void, lp_verb: *const u16, lp_file: *const u16,
        lp_parameters: *const u16, lp_directory: *const u16, n_show: i32, h_inst_app: *mut c_void,
        lp_id_list: *mut c_void, lp_class: *const u16, hkey_class: *mut c_void, dw_hot_key: u32,
        h_icon_or_monitor: *mut c_void, h_process: *mut c_void,
    }
    #[repr(C)]
    struct ShFileOpStructW {
        hwnd: *mut c_void, w_func: u32, p_from: *const u16, p_to: *const u16, f_flags: u16,
        f_any_operations_aborted: i32, h_name_mappings: *mut c_void, lpsz_progress_title: *const u16,
    }
    #[repr(C)]
    struct DropFiles { p_files: u32, pt_x: i32, pt_y: i32, f_nc: i32, f_wide: i32 }

    #[link(name = "shell32")]
    extern "system" {
        fn ShellExecuteExW(info: *mut ShellExecuteInfoW) -> i32;
        fn SHFileOperationW(op: *mut ShFileOpStructW) -> i32;
    }
    #[link(name = "user32")]
    extern "system" {
        fn OpenClipboard(hwnd: *mut c_void) -> i32;
        fn EmptyClipboard() -> i32;
        fn SetClipboardData(format: u32, mem: *mut c_void) -> *mut c_void;
        fn CloseClipboard() -> i32;
    }
    #[link(name = "kernel32")]
    extern "system" {
        fn GlobalAlloc(flags: u32, bytes: usize) -> *mut c_void;
        fn GlobalLock(mem: *mut c_void) -> *mut c_void;
        fn GlobalUnlock(mem: *mut c_void) -> i32;
        fn GlobalFree(mem: *mut c_void) -> *mut c_void;
    }

    pub fn shell(p: &Path, verb: &str) -> Result<(), String> {
        let file = wide(p.as_os_str());
        let verb_w: Vec<u16> = verb.encode_utf16().chain(Some(0)).collect();
        const SEE_MASK_INVOKEIDLIST: u32 = 0x0000_000C;
        const SEE_MASK_FLAG_NO_UI: u32 = 0x0000_0400;
        let mut info = ShellExecuteInfoW {
            cb_size: std::mem::size_of::<ShellExecuteInfoW>() as u32,
            f_mask: if verb == "open" { 0 } else { SEE_MASK_INVOKEIDLIST } | if verb == "openas" { 0 } else { SEE_MASK_FLAG_NO_UI },
            hwnd: null_mut(), lp_verb: verb_w.as_ptr(), lp_file: file.as_ptr(), lp_parameters: null(), lp_directory: null(),
            n_show: 1, h_inst_app: null_mut(), lp_id_list: null_mut(), lp_class: null(), hkey_class: null_mut(), dw_hot_key: 0,
            h_icon_or_monitor: null_mut(), h_process: null_mut(),
        };
        // SAFETY: every pointer in `info` points at a live buffer for the duration of the call.
        if unsafe { ShellExecuteExW(&mut info) } != 0 { Ok(()) } else {
            Err(if verb == "open" { "Windows has no app set to open this kind of file. Try Open with.".into() } else { "Windows couldn't do that.".into() })
        }
    }

    pub fn explorer(p: &Path, select: bool) -> Result<(), String> {
        let s = p.display().to_string(); // Windows paths can't contain quotes, so this can't break out of the quotes
        let mut c = std::process::Command::new("explorer.exe");
        if select { c.raw_arg(format!("/select,\"{s}\"")); } else { c.raw_arg(format!("\"{s}\"")); }
        c.spawn().map(|_| ()).map_err(|e| e.to_string())
    }

    pub fn copy_file(p: &Path) -> Result<(), String> {
        let path: Vec<u16> = p.as_os_str().encode_wide().chain([0, 0]).collect(); // list of one file, double-null ended
        let head = std::mem::size_of::<DropFiles>();
        let bytes = head + path.len() * 2;
        // SAFETY: standard CF_HDROP clipboard sequence; the memory belongs to the clipboard once SetClipboardData succeeds.
        unsafe {
            if OpenClipboard(null_mut()) == 0 { return Err("The clipboard is busy. Try again.".into()); }
            EmptyClipboard();
            let mem = GlobalAlloc(0x0002 | 0x0040, bytes); // GMEM_MOVEABLE | GMEM_ZEROINIT
            if mem.is_null() { CloseClipboard(); return Err("Out of memory.".into()); }
            let ptr = GlobalLock(mem) as *mut u8;
            std::ptr::write(ptr as *mut DropFiles, DropFiles { p_files: head as u32, pt_x: 0, pt_y: 0, f_nc: 0, f_wide: 1 });
            std::ptr::copy_nonoverlapping(path.as_ptr() as *const u8, ptr.add(head), path.len() * 2);
            GlobalUnlock(mem);
            let ok = !SetClipboardData(15, mem).is_null(); // CF_HDROP
            if !ok { GlobalFree(mem); }
            CloseClipboard();
            if ok { Ok(()) } else { Err("Couldn't copy to the clipboard.".into()) }
        }
    }

    pub fn recycle(p: &Path) -> Result<(), String> {
        let from: Vec<u16> = p.as_os_str().encode_wide().chain([0, 0]).collect();
        let mut op = ShFileOpStructW {
            hwnd: null_mut(), w_func: 3, p_from: from.as_ptr(), p_to: null(), // FO_DELETE
            f_flags: 0x0040 | 0x0010 | 0x0004 | 0x0400, // ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI
            f_any_operations_aborted: 0, h_name_mappings: null_mut(), lpsz_progress_title: null(),
        };
        // SAFETY: `from` outlives the call.
        if unsafe { SHFileOperationW(&mut op) } == 0 && op.f_any_operations_aborted == 0 { Ok(()) } else { Err("Couldn't move it to the Recycle Bin.".into()) }
    }
}

#[cfg(not(windows))]
mod win {
    use std::path::Path;
    pub fn shell(_: &Path, _: &str) -> Result<(), String> { Err("Windows only.".into()) }
    pub fn explorer(_: &Path, _: bool) -> Result<(), String> { Err("Windows only.".into()) }
    pub fn copy_file(_: &Path) -> Result<(), String> { Err("Windows only.".into()) }
    pub fn recycle(_: &Path) -> Result<(), String> { Err("Windows only.".into()) }
}
