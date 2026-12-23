//! Zed adapter for the independent Blood Analyzer distribution.
use std::{env, path::Path};
use zed_extension_api::{self as zed, Architecture, Os};

const VERSION: &str = env!("CARGO_PKG_VERSION");
const RELEASES: &str = "https://github.com/sharifhsn/blood-analyzer/releases/download";

struct BloodAnalyzer;

fn platform() -> zed::Result<&'static str> {
    match zed::current_platform() {
        (Os::Mac, Architecture::Aarch64) => Ok("darwin-arm64"),
        (Os::Linux, Architecture::X8664) => Ok("linux-x64"),
        _ => Err("Install blood-analyzer on PATH for this platform".into()),
    }
}

fn ensure_server() -> zed::Result<String> {
    let target = platform()?;
    let folder = format!("server-{VERSION}-{target}");
    let dir = Path::new(&folder);
    let server = dir.join("blood");
    let marker = dir.join(".ready");
    if !marker.is_file() || !server.is_file() || !dir.join("std-store/sysroot.k2").is_file() {
        let url = format!("{RELEASES}/v{VERSION}/blood-analyzer-{target}.tar.gz");
        zed::download_file(&url, &folder, zed::DownloadedFileType::GzipTar)?;
        if !server.is_file() || !dir.join("std-store/sysroot.k2").is_file() {
            return Err("Incomplete Blood Analyzer download".into());
        }
        zed::make_file_executable(&server.to_string_lossy())?;
        std::fs::write(&marker, VERSION).map_err(|e| e.to_string())?;
    }
    let root = env::current_dir().map_err(|e| e.to_string())?;
    Ok(root.join(server).to_string_lossy().into_owned())
}

impl zed::Extension for BloodAnalyzer {
    fn new() -> Self {
        Self
    }

    fn language_server_command(
        &mut self,
        _id: &zed::LanguageServerId,
        tree: &zed::Worktree,
    ) -> zed::Result<zed::Command> {
        if let Some(command) = tree.which("blood-analyzer") {
            return Ok(zed::Command {
                command,
                args: vec![],
                env: vec![],
            });
        }
        Ok(zed::Command {
            command: ensure_server()?,
            args: vec!["lsp".into()],
            env: vec![],
        })
    }
}

zed::register_extension!(BloodAnalyzer);
