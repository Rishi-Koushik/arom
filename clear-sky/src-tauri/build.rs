fn main() {
    // Android 15+ devices use 16 KB memory pages; align the native library for them.
    // (Done here because the Tauri CLI sets RUSTFLAGS, which overrides .cargo/config.toml.)
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("android") {
        println!("cargo:rustc-link-arg=-Wl,-z,max-page-size=16384");
    }
    tauri_build::build()
}
