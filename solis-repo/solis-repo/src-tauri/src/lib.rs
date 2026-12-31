mod bandeja;

use std::fs::OpenOptions;
use std::net::{SocketAddr, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent};

/// A porta do servidor do Solis: a mesma que o front chama (src/servidor.ts).
const PORTA: u16 = 8765;
/// CREATE_NO_WINDOW: o Python ganha um console sem janela, e o que ele abre
/// (PowerShell, node, git) herda esse console e também não pisca na tela.
#[cfg(windows)]
pub(crate) const SEM_JANELA: u32 = 0x0800_0000;
/// Quantas vezes seguidas o app religa um servidor que cai logo ao subir; depois
/// disso desiste (as telas dizem o que fazer) em vez de ficar num laço.
const QUEDAS_SEGUIDAS: u32 = 5;

/// O servidor que veio no instalador (scripts/montar-servidor.py). `filho` fica
/// vazio quando já havia outro respondendo na porta — o do dev (`npm run
/// backend`) —, que não é do app: o app não liga outro nem o desliga.
#[derive(Default)]
struct Servidor {
    filho: Mutex<Option<Child>>,
    saindo: AtomicBool,
}

fn porta_ocupada() -> bool {
    let endereco = SocketAddr::from(([127, 0, 0, 1], PORTA));
    TcpStream::connect_timeout(&endereco, Duration::from_millis(300)).is_ok()
}

/// O servidor.log fica ao lado do banco (backend/solis/banco.py): %APPDATA%\Solis.
/// Só guarda o que o servidor escreve na saída de erro (o que quebrar na subida);
/// o log de verdade é o solis.log. Refeito a cada abertura do app.
fn saida_de_erro(primeira: bool) -> Stdio {
    let arquivo = std::env::var_os("APPDATA").and_then(|p| {
        let pasta = PathBuf::from(p).join("Solis");
        std::fs::create_dir_all(&pasta).ok()?;
        OpenOptions::new()
            .create(true)
            .write(true)
            .truncate(primeira)
            .append(!primeira)
            .open(pasta.join("servidor.log"))
            .ok()
    });
    arquivo.map(Stdio::from).unwrap_or_else(Stdio::null)
}

fn ligar(pasta: &Path, primeira: bool) -> std::io::Result<Child> {
    // O Node que veio junto (o navegador do Solis, o npx dos servidores MCP)
    // vem antes do PATH do Windows, que pode nem ter Node.
    let mut caminhos = vec![pasta.join("node")];
    if let Some(path) = std::env::var_os("PATH") {
        caminhos.extend(std::env::split_paths(&path));
    }
    let porta = PORTA.to_string();
    let mut comando = Command::new(pasta.join("python").join("python.exe"));
    comando
        .args(["-m", "solis.no_app", &porta])
        .current_dir(pasta.join("backend"))
        .env("PATH", std::env::join_paths(caminhos).unwrap_or_default())
        .env("SOLIS_APP", "1")
        .env("PYTHONIOENCODING", "utf-8")
        .env_remove("PYTHONPATH")
        .env_remove("PYTHONHOME")
        // A ligação com o servidor: solta (o app fechou ou travou), ele desliga
        // sozinho (backend/solis/no_app.py).
        .stdin(Stdio::piped())
        .stdout(Stdio::null())
        .stderr(saida_de_erro(primeira));
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        comando.creation_flags(SEM_JANELA);
    }
    comando.spawn()
}

/// Liga o servidor se a porta estiver livre, e depois fica de olho: se ele cair,
/// liga de novo. Se a porta estiver ocupada por outro (o do dev, ou um que ficou
/// de uma abertura anterior), usa esse.
fn manter(app: tauri::AppHandle, pasta: PathBuf) {
    thread::spawn(move || {
        let estado = app.state::<Servidor>();
        let mut primeira = true;
        let mut quedas = 0;
        let mut desde = Instant::now();
        loop {
            if estado.saindo.load(Ordering::SeqCst) {
                return;
            }
            let caiu = {
                let mut filho = estado.filho.lock().unwrap();
                let saiu = matches!(filho.as_mut().map(Child::try_wait), Some(Ok(Some(_))));
                if saiu {
                    *filho = None;
                }
                saiu
            };
            if caiu {
                // Ficou de pé um bom tempo: foi uma queda, não um defeito na subida.
                quedas = if desde.elapsed() > Duration::from_secs(60) { 1 } else { quedas + 1 };
                if quedas > QUEDAS_SEGUIDAS {
                    return;
                }
            }
            let vazio = estado.filho.lock().unwrap().is_none();
            if vazio && !porta_ocupada() && !estado.saindo.load(Ordering::SeqCst) {
                match ligar(&pasta, primeira) {
                    Ok(novo) => {
                        *estado.filho.lock().unwrap() = Some(novo);
                        desde = Instant::now();
                    }
                    Err(_) => {
                        quedas += 1;
                        if quedas > QUEDAS_SEGUIDAS {
                            return;
                        }
                    }
                }
                primeira = false;
            }
            thread::sleep(Duration::from_secs(2));
        }
    });
}

/// Solta a ligação com o servidor e espera ele desligar com calma (fechar o
/// navegador dele). Só ele: um programa que o Solis abriu a pedido segue aberto.
fn desligar(app: &tauri::AppHandle) {
    let Some(estado) = app.try_state::<Servidor>() else { return };
    estado.saindo.store(true, Ordering::SeqCst);
    let Some(mut filho) = estado.filho.lock().unwrap().take() else { return };
    drop(filho.stdin.take());
    let inicio = Instant::now();
    while inicio.elapsed() < Duration::from_secs(10) {
        if !matches!(filho.try_wait(), Ok(None)) {
            return;
        }
        thread::sleep(Duration::from_millis(100));
    }
    let _ = filho.kill();
    let _ = filho.wait();
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    // No dev não: com o Solis instalado aberto, o `tauri dev` sairia na hora.
    #[cfg(not(debug_assertions))]
    if bandeja::ja_aberto(bandeja::PORTA_UNICA, !std::env::args().any(|a| a == bandeja::NA_BANDEJA)) {
        return;
    }
    tauri::Builder::default()
        .plugin(tauri_plugin_autostart::Builder::new().arg(bandeja::NA_BANDEJA).build())
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, _, evento| {
                    if evento.state() == tauri_plugin_global_shortcut::ShortcutState::Pressed {
                        bandeja::ao_apertar(app);
                    }
                })
                .build(),
        )
        .manage(Servidor::default())
        .manage(bandeja::Bandeja::default())
        .invoke_handler(tauri::generate_handler![
            bandeja::app_estado,
            bandeja::app_iniciar,
            bandeja::app_ficar,
            bandeja::app_atalho,
            bandeja::app_mostrar
        ])
        .setup(|app| {
            // Só no app instalado: o servidor vem nos recursos do instalador. No
            // dev a pasta não existe, e quem liga é o Vite (backend/junto.mjs).
            let pasta = app.path().resource_dir()?.join("servidor");
            let instalado = pasta.join("python").join("python.exe").is_file();
            if instalado {
                manter(app.handle().clone(), pasta);
            }
            // A janela principal nasce escondida (tauri.conf.json): quem mostra é
            // a bandeja, menos quando foi o Windows que abriu o Solis.
            bandeja::montar(app.handle(), instalado)?;
            Ok(())
        })
        // No Solis instalado, fechar a janela guarda ele na bandeja, ouvindo (dá pra
        // mudar em Configurações → Geral). Fechada de vez, sai: a ilha (a janela da chamada)
        // fica escondida e, sozinha, segurava o app aberto: o Matheus fechou o
        // Solis e o processo seguiu vivo, sem a escuta nem nada que servisse
        // (18/11/2026). A escuta e a conversa moram na principal.
        .on_window_event(|janela, evento| {
            if janela.label() != "main" {
                return;
            }
            match evento {
                tauri::WindowEvent::CloseRequested { api, .. } if bandeja::fica_ao_fechar(janela.app_handle()) => {
                    api.prevent_close();
                    bandeja::guardar_janela(janela);
                }
                tauri::WindowEvent::Destroyed => janela.app_handle().exit(0),
                _ => {}
            }
        })
        .build(tauri::generate_context!())
        .expect("erro ao iniciar o Solis")
        .run(|app, evento| {
            if let RunEvent::Exit = evento {
                desligar(app);
            }
        });
}
