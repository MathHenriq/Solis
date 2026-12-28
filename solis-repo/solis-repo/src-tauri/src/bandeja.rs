//! Morar no Windows (27/12/2026): iniciar com ele, o ícone perto do relógio, o
//! atalho de teclado de qualquer lugar e uma janela só. A tela mexe nisto em
//! Configurações → Geral (src/views/CartaoNoWindows.tsx).
use std::io::{Read, Write};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Mutex, OnceLock};
use std::thread;
use std::time::Duration;

use serde::{Deserialize, Serialize};
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{AppHandle, Emitter, Manager, State};
use tauri_plugin_autostart::ManagerExt as _;
use tauri_plugin_global_shortcut::{GlobalShortcutExt as _, Shortcut};

/// Com que o Windows abre o Solis: sem janela, só o ícone e a escuta.
pub const NA_BANDEJA: &str = "--bandeja";
/// O aviso pra tela (src/tauri.ts, useAtalho).
pub const EVENTO_ATALHO: &str = "solis://atalho";
/// A janela foi pra bandeja (true) ou voltou (src/janelaEmFrente.ts).
const EVENTO_GUARDADA: &str = "solis://guardada";
/// Ctrl+Alt é o AltGr: no teclado ABNT2 o S não escreve nada com ele, então não
/// tira caractere nenhum de quem digita.
const ATALHO_PADRAO: &str = "Ctrl+Alt+KeyS";
/// A porta por onde um segundo Solis avisa o primeiro. Só em 127.0.0.1.
#[cfg_attr(debug_assertions, allow(dead_code))]
pub const PORTA_UNICA: u16 = 8764;
const MOSTRAR: &[u8; 8] = b"solis:1\n";
const SO_OLHAR: &[u8; 8] = b"solis:0\n";
const RESPOSTA: &[u8; 8] = b"solis:ok";

/// O que ele escolheu. Num arquivo ao lado do banco (%APPDATA%\Solis\app.json),
/// porque vale antes de o servidor subir.
#[derive(Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct Ajustes {
    /// Vazio: ninguém escolheu ainda, e a primeira abertura liga.
    iniciar: Option<bool>,
    /// Fechar a janela guarda o Solis na bandeja, em vez de sair.
    ficar: bool,
    /// Vazio: sem atalho.
    atalho: String,
}

impl Default for Ajustes {
    fn default() -> Self {
        Self { iniciar: None, ficar: true, atalho: ATALHO_PADRAO.into() }
    }
}

#[derive(Default)]
pub struct Bandeja {
    ajustes: Mutex<Ajustes>,
    /// O atalho não pegou (outro programa usa), e por quê.
    atalho_falhou: Mutex<Option<String>>,
    /// Veio do instalador? No dev, fechar a janela sai, e nada inicia sozinho.
    pub instalado: AtomicBool,
}

/// O que a tela mostra.
#[derive(Serialize)]
pub struct Estado {
    instalado: bool,
    iniciar: bool,
    ficar: bool,
    atalho: String,
    atalho_falhou: Option<String>,
}

fn arquivo() -> Option<PathBuf> {
    std::env::var_os("APPDATA").map(|p| PathBuf::from(p).join("Solis").join("app.json"))
}

fn ler() -> Ajustes {
    arquivo()
        .and_then(|a| std::fs::read(a).ok())
        .and_then(|t| serde_json::from_slice(&t).ok())
        .unwrap_or_default()
}

fn guardar(ajustes: &Ajustes) -> Result<(), String> {
    let destino = arquivo().ok_or("não achei a pasta de dados do Solis")?;
    let gravar = || -> std::io::Result<()> {
        if let Some(pasta) = destino.parent() {
            std::fs::create_dir_all(pasta)?;
        }
        // Escreve ao lado e troca: desligar o PC no meio não deixa pela metade.
        let novo = destino.with_extension("json.novo");
        std::fs::write(&novo, serde_json::to_vec_pretty(ajustes)?)?;
        std::fs::rename(&novo, &destino)
    };
    gravar().map_err(|e| format!("não guardei a escolha: {e}"))
}

pub fn mostrar(app: &AppHandle) {
    if let Some(janela) = app.get_webview_window("main") {
        let _ = janela.show();
        let _ = janela.unminimize();
        let _ = janela.set_focus();
        let _ = app.emit_to("main", EVENTO_GUARDADA, false);
    }
}

/// O X da janela: some, e a página fica sabendo (sozinha não percebe).
pub fn guardar_janela(janela: &tauri::Window) {
    let _ = janela.hide();
    let _ = janela.emit_to("main", EVENTO_GUARDADA, true);
}

/// Fechar a janela principal guarda na bandeja? (lib.rs)
pub fn fica_ao_fechar(app: &AppHandle) -> bool {
    let estado = app.state::<Bandeja>();
    let ficar = estado.ajustes.lock().unwrap().ficar;
    // Sem o ícone não haveria como voltar nem como sair.
    ficar && estado.instalado.load(Ordering::SeqCst) && app.tray_by_id("solis").is_some()
}

// — Uma janela só ————————————————————————————————————————————————————————————————
//
// Com o Solis na bandeja, clicar no atalho dele abriria um segundo (dois ouvindo o
// "Solis"). O segundo pede ao primeiro pra aparecer, e sai.

static APP: OnceLock<AppHandle> = OnceLock::new();
static MOSTRAR_AO_LIGAR: AtomicBool = AtomicBool::new(false);

/// Já tem um Solis aberto? Se não, este passa a ser o que atende.
#[cfg_attr(debug_assertions, allow(dead_code))]
pub fn ja_aberto(porta: u16, mostrar_o_outro: bool) -> bool {
    let endereco = SocketAddr::from(([127, 0, 0, 1], porta));
    if let Ok(escuta) = TcpListener::bind(endereco) {
        thread::spawn(move || atender(escuta));
        return false;
    }
    let perguntar = || -> std::io::Result<bool> {
        let mut c = TcpStream::connect_timeout(&endereco, Duration::from_secs(1))?;
        c.set_read_timeout(Some(Duration::from_secs(3)))?;
        c.write_all(if mostrar_o_outro { MOSTRAR } else { SO_OLHAR })?;
        let mut r = [0u8; 8];
        c.read_exact(&mut r)?;
        Ok(&r == RESPOSTA)
    };
    // Outro programa na porta: não responde como o Solis, e este abre assim mesmo.
    perguntar().unwrap_or(false)
}

fn atender(escuta: TcpListener) {
    for c in escuta.incoming() {
        let Ok(mut c) = c else { continue };
        let _ = c.set_read_timeout(Some(Duration::from_secs(1)));
        let mut pedido = [0u8; 8];
        // Uma página que tente a porta manda "POST / H...": não é nenhum dos dois.
        if c.read_exact(&mut pedido).is_err() || (&pedido != MOSTRAR && &pedido != SO_OLHAR) {
            continue;
        }
        if &pedido == MOSTRAR {
            match APP.get() {
                Some(app) => mostrar(app),
                None => MOSTRAR_AO_LIGAR.store(true, Ordering::SeqCst),
            }
        }
        let _ = c.write_all(RESPOSTA);
    }
}

// — Ligar tudo ———————————————————————————————————————————————————————————————————

pub fn montar(app: &AppHandle, instalado: bool) -> tauri::Result<()> {
    let estado = app.state::<Bandeja>();
    estado.instalado.store(instalado, Ordering::SeqCst);
    *estado.ajustes.lock().unwrap() = ler();

    let abrir = MenuItem::with_id(app, "abrir", "Abrir o Solis", true, None::<&str>)?;
    let sair = MenuItem::with_id(app, "sair", "Sair", true, None::<&str>)?;
    let mut icone = TrayIconBuilder::with_id("solis")
        .tooltip("Solis")
        .menu(&Menu::with_items(app, &[&abrir, &sair])?)
        .show_menu_on_left_click(false)
        .on_menu_event(|app, e| match e.id.as_ref() {
            "abrir" => mostrar(app),
            "sair" => app.exit(0),
            _ => {}
        })
        .on_tray_icon_event(|icone, e| {
            if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = e {
                mostrar(icone.app_handle());
            }
        });
    if let Some(imagem) = app.default_window_icon() {
        icone = icone.icon(imagem.clone());
    }
    // Sem o ícone o Solis segue: fechar a janela volta a sair (fica_ao_fechar).
    let _ = icone.build(app);

    let atalho = estado.ajustes.lock().unwrap().atalho.clone();
    if !atalho.is_empty() {
        *estado.atalho_falhou.lock().unwrap() = registrar(app, &atalho).err();
    }

    if instalado {
        ligar_no_inicio(app);
        // Fora do caminho da janela: são três chamadas ao `reg`.
        std::thread::spawn(registrar_endereco);
    }

    let _ = APP.set(app.clone());
    let so_na_bandeja = instalado && std::env::args().any(|a| a == NA_BANDEJA) && app.tray_by_id("solis").is_some();
    if !so_na_bandeja || MOSTRAR_AO_LIGAR.load(Ordering::SeqCst) {
        mostrar(app);
    }
    Ok(())
}

/// O endereço `solis:` abre a janela: é o clique num aviso (avisar_windows.ps1).
/// Quem ele chama é um segundo solis.exe, que mostra o que já está aberto e sai.
/// O que vem depois do `solis:` não é lido: uma página que o use só abre a janela.
fn registrar_endereco() {
    let Ok(exe) = std::env::current_exe() else { return };
    let comando = format!("\"{}\" \"%1\"", exe.display());
    for args in [
        vec!["add", ENDERECO, "/ve", "/d", "URL:Solis", "/f"],
        vec!["add", ENDERECO, "/v", "URL Protocol", "/d", "", "/f"],
        vec!["add", ENDERECO_ABRIR, "/ve", "/d", &comando, "/f"],
    ] {
        reg(&args);
    }
}

/// Na primeira abertura, liga o "iniciar com o Windows". Depois, só refaz o que
/// uma desinstalação apagou: se ele desligou pelo Gerenciador de Tarefas (que
/// deixa a entrada e marca como desligada), fica desligado.
fn ligar_no_inicio(app: &AppHandle) {
    let estado = app.state::<Bandeja>();
    let escolha = estado.ajustes.lock().unwrap().iniciar;
    let ligado = app.autolaunch().is_enabled().unwrap_or(false);
    if escolha == Some(false) || ligado || (escolha == Some(true) && tem_entrada()) {
        return;
    }
    if ligar(app).is_ok() && escolha.is_none() {
        let mut a = estado.ajustes.lock().unwrap();
        a.iniciar = Some(true);
        let _ = guardar(&a);
    }
}

/// Liga o "iniciar com o Windows". Num usuário novo a chave "Run" pode ainda não
/// existir, e o plugin não a cria (visto num Windows limpo do GitHub, 27/12/2026).
fn ligar(app: &AppHandle) -> Result<(), String> {
    if app.autolaunch().enable().is_ok() {
        return Ok(());
    }
    reg(&["add", RUN, "/f"]);
    app.autolaunch().enable().map_err(|e| e.to_string())
}

/// A entrada do Solis existe no "Run" do Windows, ligada ou não?
fn tem_entrada() -> bool {
    reg(&["query", RUN, "/v", "Solis"]).unwrap_or(true)
}

const ENDERECO: &str = r"HKCU\Software\Classes\solis";
const ENDERECO_ABRIR: &str = r"HKCU\Software\Classes\solis\shell\open\command";
const RUN: &str = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run";

/// O `reg` do Windows, sem janela. None: nem rodou.
#[cfg(windows)]
fn reg(args: &[&str]) -> Option<bool> {
    use std::os::windows::process::CommandExt;
    use std::process::{Command, Stdio};
    let mut comando = Command::new("reg");
    comando.args(args).creation_flags(crate::SEM_JANELA).stdout(Stdio::null()).stderr(Stdio::null());
    comando.status().ok().map(|s| s.success())
}

#[cfg(not(windows))]
fn reg(_: &[&str]) -> Option<bool> {
    None
}

// — O atalho ———————————————————————————————————————————————————————————————————

fn entender(atalho: &str) -> Result<Shortcut, String> {
    let s: Shortcut = atalho.parse().map_err(|_| "não entendi esse atalho".to_string())?;
    let sem_modificador = s.mods.is_empty() || s.mods == tauri_plugin_global_shortcut::Modifiers::SHIFT;
    if sem_modificador && !s.key.to_string().starts_with('F') {
        // Um "S" sozinho pararia de escrever S em todo programa.
        return Err("use Ctrl, Alt ou a tecla do Windows junto".into());
    }
    Ok(s)
}

fn registrar(app: &AppHandle, atalho: &str) -> Result<(), String> {
    app.global_shortcut()
        .register(entender(atalho)?)
        .map_err(|_| "outro programa já usa esse atalho".to_string())
}

pub fn ao_apertar(app: &AppHandle) {
    let _ = app.emit_to("main", EVENTO_ATALHO, ());
}

// — O que a tela pede ————————————————————————————————————————————————————————————

#[tauri::command]
pub fn app_estado(app: AppHandle, estado: State<'_, Bandeja>) -> Estado {
    let a = estado.ajustes.lock().unwrap().clone();
    let atalho_falhou = estado.atalho_falhou.lock().unwrap().clone();
    Estado {
        instalado: estado.instalado.load(Ordering::SeqCst),
        // O de verdade, não o que ele escolheu: o Gerenciador de Tarefas também muda.
        iniciar: app.autolaunch().is_enabled().unwrap_or(false),
        ficar: a.ficar,
        atalho: a.atalho,
        atalho_falhou,
    }
}

#[tauri::command]
pub fn app_iniciar(app: AppHandle, estado: State<'_, Bandeja>, ligado: bool) -> Result<(), String> {
    if !estado.instalado.load(Ordering::SeqCst) {
        return Err("só no Solis instalado".into());
    }
    let auto = app.autolaunch();
    if ligado {
        ligar(&app)?;
    } else if let Err(e) = auto.disable() {
        // Desligar o que já não existe dá erro nesta versão do plugin.
        if auto.is_enabled().unwrap_or(true) {
            return Err(e.to_string());
        }
    }
    let mut a = estado.ajustes.lock().unwrap();
    a.iniciar = Some(ligado);
    guardar(&a)
}

#[tauri::command]
pub fn app_ficar(estado: State<'_, Bandeja>, ligado: bool) -> Result<(), String> {
    let mut a = estado.ajustes.lock().unwrap();
    a.ficar = ligado;
    guardar(&a)
}

/// Troca o atalho; vazio tira. Se o novo não pegar, o de antes continua.
#[tauri::command]
pub fn app_atalho(app: AppHandle, estado: State<'_, Bandeja>, atalho: String) -> Result<(), String> {
    let antes = estado.ajustes.lock().unwrap().atalho.clone();
    if !atalho.is_empty() {
        entender(&atalho)?;
    }
    let _ = app.global_shortcut().unregister_all();
    if !atalho.is_empty() {
        if let Err(e) = registrar(&app, &atalho) {
            if !antes.is_empty() {
                *estado.atalho_falhou.lock().unwrap() = registrar(&app, &antes).err();
            }
            return Err(e);
        }
    }
    *estado.atalho_falhou.lock().unwrap() = None;
    let mut a = estado.ajustes.lock().unwrap();
    a.atalho = atalho;
    guardar(&a)
}

#[tauri::command]
pub fn app_mostrar(app: AppHandle) {
    mostrar(&app);
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn o_atalho_padrao_vale_e_tecla_solta_nao() {
        assert!(entender(ATALHO_PADRAO).is_ok());
        assert!(entender("F9").is_ok());
        assert!(entender("KeyS").is_err() && entender("Shift+KeyS").is_err() && entender("Ctrl+").is_err());
    }

    #[test]
    fn arquivo_velho_ou_incompleto_usa_o_padrao() {
        let a: Ajustes = serde_json::from_str(r#"{"ficar": false}"#).unwrap();
        assert!(!a.ficar && a.iniciar.is_none() && a.atalho == ATALHO_PADRAO);
    }

    #[test]
    fn o_segundo_solis_acha_o_primeiro() {
        let porta = 18764;
        assert!(!ja_aberto(porta, true));
        assert!(ja_aberto(porta, false));
        assert!(!MOSTRAR_AO_LIGAR.load(Ordering::SeqCst)); // só olhou
        assert!(ja_aberto(porta, true));
        assert!(MOSTRAR_AO_LIGAR.load(Ordering::SeqCst));
    }

    #[test]
    fn outro_programa_na_porta_nao_impede_de_abrir() {
        let porta = 18765;
        let escuta = TcpListener::bind(("127.0.0.1", porta)).unwrap();
        thread::spawn(move || {
            for c in escuta.incoming() {
                let _ = c.unwrap().write_all(b"HTTP/1.1 400 Bad Request\r\n\r\n");
            }
        });
        assert!(!ja_aberto(porta, true));
    }

    #[test]
    fn uma_pagina_batendo_na_porta_nao_mostra_a_janela() {
        let porta = 18766;
        assert!(!ja_aberto(porta, false));
        let mut c = TcpStream::connect(("127.0.0.1", porta)).unwrap();
        c.write_all(b"POST / HTTP/1.1\r\n\r\nsolis:1\n").unwrap();
        let mut r = Vec::new();
        let _ = c.read_to_end(&mut r);
        assert!(r.is_empty());
    }
}
