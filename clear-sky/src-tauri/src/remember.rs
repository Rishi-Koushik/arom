//! "Stay signed in on this laptop": keeps the account keys in one file, sealed with Windows DPAPI.
//!
//! - The file is `%LOCALAPPDATA%\BackslashZero\remember.bin`.
//! - DPAPI ties it to this Windows user on this PC: copied to another PC or read by another Windows
//!   account, it can't be opened. Anyone who can sign in to this Windows account can open it, the same as
//!   any "remember me" in a desktop app.
//! - It holds the recovery-kit keys (never the password). Signing out deletes it.
//! - Plain FFI to crypt32 / kernel32: no extra crates.

use std::fs;
use std::path::PathBuf;

fn file() -> PathBuf {
    let base = std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(std::env::temp_dir);
    let dir = base.join("ClearSky");
    let _ = fs::create_dir_all(&dir);
    dir.join("remember.bin")
}

#[cfg(windows)]
mod dpapi {
    use std::ffi::c_void;
    use std::ptr::{null, null_mut};

    #[repr(C)]
    struct Blob { cb: u32, pb: *mut u8 }

    #[link(name = "crypt32")]
    extern "system" {
        fn CryptProtectData(data_in: *const Blob, descr: *const u16, entropy: *const Blob, reserved: *mut c_void,
                            prompt: *mut c_void, flags: u32, data_out: *mut Blob) -> i32;
        fn CryptUnprotectData(data_in: *const Blob, descr: *mut *mut u16, entropy: *const Blob, reserved: *mut c_void,
                              prompt: *mut c_void, flags: u32, data_out: *mut Blob) -> i32;
    }
    #[link(name = "kernel32")]
    extern "system" { fn LocalFree(mem: *mut c_void) -> *mut c_void; }

    const UI_FORBIDDEN: u32 = 0x1;
    const ENTROPY: &[u8] = b"ClearSky/remember/v1";

    fn run(input: &[u8], seal: bool) -> Option<Vec<u8>> {
        let mut buf = input.to_vec();
        let mut ent = ENTROPY.to_vec();
        let inb = Blob { cb: buf.len() as u32, pb: buf.as_mut_ptr() };
        let entb = Blob { cb: ent.len() as u32, pb: ent.as_mut_ptr() };
        let mut out = Blob { cb: 0, pb: null_mut() };
        // SAFETY: the blobs point at live Vecs for the whole call; the output buffer is freed with LocalFree as documented.
        let ok = unsafe {
            if seal { CryptProtectData(&inb, null(), &entb, null_mut(), null_mut(), UI_FORBIDDEN, &mut out) }
            else { CryptUnprotectData(&inb, null_mut(), &entb, null_mut(), null_mut(), UI_FORBIDDEN, &mut out) }
        };
        if ok == 0 || out.pb.is_null() { return None; }
        let v = unsafe { std::slice::from_raw_parts(out.pb, out.cb as usize).to_vec() };
        unsafe { LocalFree(out.pb as *mut c_void); }
        Some(v)
    }
    pub fn seal(b: &[u8]) -> Option<Vec<u8>> { run(b, true) }
    pub fn open(b: &[u8]) -> Option<Vec<u8>> { run(b, false) }
}

#[cfg(not(windows))]
mod dpapi { // no OS key store wired up off Windows: never write the keys in the clear
    pub fn seal(_: &[u8]) -> Option<Vec<u8>> { None }
    pub fn open(_: &[u8]) -> Option<Vec<u8>> { None }
}

#[tauri::command]
pub fn remember_save(secret: String) -> Result<(), String> {
    if secret.len() > 4096 { return Err("Too large.".into()); }
    let sealed = dpapi::seal(secret.as_bytes()).ok_or("Windows couldn't protect the sign-in on this laptop.")?;
    fs::write(file(), sealed).map_err(|e| e.to_string())
}

#[tauri::command]
pub fn remember_load() -> Option<String> {
    let raw = fs::read(file()).ok()?;
    String::from_utf8(dpapi::open(&raw)?).ok()
}

#[tauri::command]
pub fn remember_clear() {
    let _ = fs::remove_file(file());
}
