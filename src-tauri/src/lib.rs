mod backend;
mod remember;
mod localfiles;
use std::net::ToSocketAddrs;

/// Checks that a domain really exists by resolving it through the system DNS.
/// Returns the addresses it resolves to, or an error message the UI can show.
#[tauri::command]
async fn check_domain(domain: String) -> Result<Vec<String>, String> {
    let d = domain.trim().trim_end_matches('.').to_lowercase();
    let valid = !d.is_empty()
        && d.len() <= 253
        && d.contains('.')
        && d.split('.').all(|l| {
            !l.is_empty()
                && l.len() <= 63
                && !l.starts_with('-')
                && !l.ends_with('-')
                && l.chars().all(|c| c.is_ascii_alphanumeric() || c == '-')
        });
    if !valid {
        return Err("That doesn't look like a valid domain.".into());
    }
    // DNS lookups block, so run them off the UI thread.
    tauri::async_runtime::spawn_blocking(move || {
        let mut addrs: Vec<String> = Vec::new();
        for host in [d.clone(), format!("www.{d}")] {
            if let Ok(it) = (host.as_str(), 443).to_socket_addrs() {
                for a in it {
                    let ip = a.ip().to_string();
                    if !addrs.contains(&ip) {
                        addrs.push(ip);
                    }
                }
            }
            if !addrs.is_empty() {
                break;
            }
        }
        if addrs.is_empty() {
            Err(format!("No DNS records found for {d}. Check the spelling or your internet connection."))
        } else {
            addrs.truncate(3);
            Ok(addrs)
        }
    })
    .await
    .map_err(|e| e.to_string())?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_notification::init())
        .invoke_handler(tauri::generate_handler![check_domain, backend::start_network, backend::backend_alive, backend::backend_stop, backend::backend_log,
            remember::remember_save, remember::remember_load, remember::remember_clear,
            localfiles::local_dir, localfiles::local_list, localfiles::local_save, localfiles::local_read, localfiles::local_action])
        .run(tauri::generate_context!())
        .expect("error while running Clear Sky");
}

