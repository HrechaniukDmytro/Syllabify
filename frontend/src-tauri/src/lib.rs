use std::io;
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent, State};
use tauri_plugin_shell::ShellExt;
use tauri_plugin_shell::process::{CommandChild, CommandEvent};

struct ApiServer {
    child: Mutex<Option<CommandChild>>,
    base_url: String,
}

impl ApiServer {
    fn stop(&self) {
        match self.child.lock() {
            Ok(mut child) => {
                if let Some(child) = child.take() {
                    if let Err(error) = child.kill() {
                        eprintln!("Failed to stop the local API: {error}");
                    }
                }
            }
            Err(error) => eprintln!("Failed to access the local API process: {error}"),
        }
    }
}

#[tauri::command]
fn api_base_url(server: State<'_, ApiServer>) -> String {
    server.base_url.clone()
}

fn available_port() -> io::Result<u16> {
    let listener = TcpListener::bind(("127.0.0.1", 0))?;
    Ok(listener.local_addr()?.port())
}

fn wait_for_api(port: u16) -> io::Result<()> {
    let address = SocketAddr::from(([127, 0, 0, 1], port));
    let deadline = Instant::now() + Duration::from_secs(30);

    loop {
        if TcpStream::connect_timeout(&address, Duration::from_millis(100)).is_ok() {
            return Ok(());
        }
        if Instant::now() >= deadline {
            return Err(io::Error::new(
                io::ErrorKind::TimedOut,
                format!("The local API did not start on port {port} within 30 seconds."),
            ));
        }
        thread::sleep(Duration::from_millis(100));
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .invoke_handler(tauri::generate_handler![api_base_url])
        .setup(|app| {
            let port = available_port()?;
            let port_argument = port.to_string();
            let (mut events, child) = app
                .shell()
                .sidecar("syllabify-api")?
                .args(["--port", port_argument.as_str()])
                .set_process_group(true)
                .kill_on_drop(true)
                .spawn()?;

            tauri::async_runtime::spawn(async move {
                while let Some(event) = events.recv().await {
                    match event {
                        CommandEvent::Stdout(line) => {
                            println!("API: {}", String::from_utf8_lossy(&line).trim_end());
                        }
                        CommandEvent::Stderr(line) => {
                            eprintln!("API: {}", String::from_utf8_lossy(&line).trim_end());
                        }
                        CommandEvent::Error(error) => eprintln!("API process error: {error}"),
                        CommandEvent::Terminated(payload) => {
                            eprintln!("API process terminated: {payload:?}");
                        }
                        _ => {}
                    }
                }
            });

            if let Err(error) = wait_for_api(port) {
                if let Err(kill_error) = child.kill() {
                    return Err(io::Error::other(format!(
                        "{error} Failed to stop the sidecar after startup failure: \
                         {kill_error}"
                    ))
                    .into());
                }
                return Err(error.into());
            }

            app.manage(ApiServer {
                child: Mutex::new(Some(child)),
                base_url: format!("http://127.0.0.1:{port}"),
            });

            if cfg!(debug_assertions) {
                app.handle().plugin(
                    tauri_plugin_log::Builder::default()
                        .level(log::LevelFilter::Info)
                        .build(),
                )?;
            }
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building tauri application");

    app.run(|app_handle, event| {
        if let RunEvent::Exit = event {
            app_handle.state::<ApiServer>().stop();
        }
    });
}
