//! Loopback-only (`127.0.0.1`) HTTP API server embedded inside Tauri 2 desktop app.
//! Reuses zero extra crates (`tokio` + `std::process::Command` + `std::fs`) so the
//! standalone macOS `.app` bundle has the exact same 100% live SQLite Vault,
//! scanned PDF proofs, HTTP 206 video/audio streaming, PDF import, and 1-click
//! rendering as the web dev server.

use serde_json::{json, Value};
use std::collections::HashMap;
use std::io::SeekFrom;
use std::path::{Component, Path, PathBuf};
use std::process::Stdio;
use std::sync::{Arc, Mutex};
use tokio::fs::File;
use tokio::io::{AsyncReadExt, AsyncSeekExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::process::Command;

const MAX_JSON_BODY: usize = 4 * 1024 * 1024;
const MAX_UPLOAD_JSON_BODY: usize = 20 * 1024 * 1024;
const MAX_PDF_BODY: usize = 120 * 1024 * 1024;

#[derive(Clone)]
pub struct LocalApiContext {
    pub repo_root: PathBuf,
    pub data_dir: PathBuf,
    pub cache_dir: PathBuf,
    pub active_job: Arc<Mutex<Option<String>>>,
}

impl LocalApiContext {
    pub fn resolve_repo_root() -> PathBuf {
        if let Ok(env_root) = std::env::var("ISLAMIC_REEL_REPO_ROOT") {
            let p = PathBuf::from(env_root);
            if p.join("workers/py-ai/studio_ops.py").exists() {
                return p;
            }
        }
        let manifest_root = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("..")
            .join("..")
            .join("..");
        if let Ok(canon) = manifest_root.canonicalize() {
            if canon.join("workers/py-ai/studio_ops.py").exists() {
                return canon;
            }
        }
        std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."))
    }

    fn py_bin(&self) -> PathBuf {
        self.repo_root.join("workers/py-ai/.venv/bin/python")
    }

    fn studio_ops(&self) -> PathBuf {
        self.repo_root.join("workers/py-ai/studio_ops.py")
    }

    fn scenes_dir(&self) -> PathBuf {
        self.repo_root.join("assets-core/scenes")
    }
}

pub async fn start_local_api(ctx: LocalApiContext) -> std::io::Result<String> {
    let listener = match TcpListener::bind("127.0.0.1:14210").await {
        Ok(l) => l,
        Err(_) => TcpListener::bind("127.0.0.1:0").await?,
    };
    let addr = listener.local_addr()?;
    let url = format!("http://127.0.0.1:{}", addr.port());

    tokio::spawn(async move {
        loop {
            match listener.accept().await {
                Ok((stream, _)) => {
                    let c = ctx.clone();
                    tokio::spawn(async move {
                        let _ = handle_conn(stream, c).await;
                    });
                }
                Err(_) => break,
            }
        }
    });

    Ok(url)
}

fn sanitize_name(raw: &str) -> String {
    let mut last = String::new();
    for comp in Path::new(raw).components() {
        if let Component::Normal(os) = comp {
            last = os.to_string_lossy().to_string();
        }
    }
    last
}

fn percent_decode(input: &str) -> String {
    let bytes = input.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            if let Ok(hex) = std::str::from_utf8(&bytes[i + 1..i + 3]) {
                if let Ok(v) = u8::from_str_radix(hex, 16) {
                    out.push(v);
                    i += 3;
                    continue;
                }
            }
        } else if bytes[i] == b'+' {
            out.push(b' ');
            i += 1;
            continue;
        }
        out.push(bytes[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).to_string()
}

fn parse_query(qs: &str) -> HashMap<String, String> {
    let mut map = HashMap::new();
    if qs.is_empty() {
        return map;
    }
    for pair in qs.split('&') {
        if pair.is_empty() {
            continue;
        }
        let mut it = pair.splitn(2, '=');
        let k = percent_decode(it.next().unwrap_or(""));
        let v = percent_decode(it.next().unwrap_or(""));
        map.insert(k, v);
    }
    map
}

fn content_type_for(path: &Path) -> &'static str {
    match path
        .extension()
        .and_then(|s| s.to_str())
        .unwrap_or("")
        .to_lowercase()
        .as_str()
    {
        "mp4" => "video/mp4",
        "wav" => "audio/wav",
        "mp3" => "audio/mpeg",
        "srt" => "text/plain; charset=utf-8",
        "jpg" | "jpeg" => "image/jpeg",
        "png" => "image/png",
        "webp" => "image/webp",
        "json" => "application/json; charset=utf-8",
        _ => "application/octet-stream",
    }
}

fn cors_headers(origin: Option<&str>) -> String {
    let allow = match origin {
        Some(o)
            if o.starts_with("tauri://")
                || o.starts_with("http://tauri.localhost")
                || o.starts_with("https://tauri.localhost")
                || o.starts_with("http://127.0.0.1")
                || o.starts_with("http://localhost") =>
        {
            o
        }
        _ => "*",
    };
    format!(
        "Access-Control-Allow-Origin: {allow}\r\n\
         Access-Control-Allow-Methods: GET, POST, HEAD, OPTIONS\r\n\
         Access-Control-Allow-Headers: Content-Type, Range\r\n\
         Access-Control-Expose-Headers: Content-Range, Content-Length, Accept-Ranges\r\n"
    )
}

async fn send_bytes(
    stream: &mut TcpStream,
    status: &str,
    content_type: &str,
    cors: &str,
    extra_headers: &str,
    body: &[u8],
    is_head: bool,
) -> std::io::Result<()> {
    let head = format!(
        "HTTP/1.1 {status}\r\n\
         Content-Type: {content_type}\r\n\
         Content-Length: {}\r\n\
         Cache-Control: no-store\r\n\
         Connection: close\r\n\
         {cors}{extra_headers}\r\n",
        body.len()
    );
    stream.write_all(head.as_bytes()).await?;
    if !is_head {
        stream.write_all(body).await?;
    }
    stream.flush().await
}

async fn send_json(
    stream: &mut TcpStream,
    status: &str,
    cors: &str,
    val: &Value,
) -> std::io::Result<()> {
    let bytes = serde_json::to_vec(val).unwrap_or_else(|_| b"{}".to_vec());
    send_bytes(
        stream,
        status,
        "application/json; charset=utf-8",
        cors,
        "",
        &bytes,
        false,
    )
    .await
}

async fn send_file_range(
    stream: &mut TcpStream,
    target: &Path,
    cors: &str,
    range_hdr: Option<&str>,
    download_name: Option<&str>,
    is_head: bool,
) -> std::io::Result<()> {
    let meta = match tokio::fs::metadata(target).await {
        Ok(m) if m.is_file() => m,
        _ => {
            return send_json(
                stream,
                "404 Not Found",
                cors,
                &json!({"error": "File not found"}),
            )
            .await;
        }
    };
    let total = meta.len();
    let ct = content_type_for(target);
    let disp = download_name
        .map(|n| format!("Content-Disposition: attachment; filename=\"{n}\"\r\n"))
        .unwrap_or_default();

    let (status, start, end, extra) = if let Some(rh) = range_hdr {
        if let Some(spec) = rh.strip_prefix("bytes=") {
            let mut parts = spec.splitn(2, '-');
            let s = parts
                .next()
                .unwrap_or("0")
                .trim()
                .parse::<u64>()
                .unwrap_or(0)
                .min(total.saturating_sub(1));
            let e = match parts.next().map(|v| v.trim()).filter(|v| !v.is_empty()) {
                Some(ev) => ev
                    .parse::<u64>()
                    .unwrap_or(total.saturating_sub(1))
                    .min(total.saturating_sub(1)),
                None => total.saturating_sub(1),
            };
            let range_line = format!(
                "Accept-Ranges: bytes\r\nContent-Range: bytes {s}-{e}/{total}\r\n{disp}"
            );
            ("206 Partial Content", s, e, range_line)
        } else {
            (
                "200 OK",
                0,
                total.saturating_sub(1),
                format!("Accept-Ranges: bytes\r\n{disp}"),
            )
        }
    } else {
        (
            "200 OK",
            0,
            total.saturating_sub(1),
            format!("Accept-Ranges: bytes\r\n{disp}"),
        )
    };

    let len = if total == 0 { 0 } else { end - start + 1 };
    let head = format!(
        "HTTP/1.1 {status}\r\n\
         Content-Type: {ct}\r\n\
         Content-Length: {len}\r\n\
         Connection: close\r\n\
         {cors}{extra}\r\n"
    );
    stream.write_all(head.as_bytes()).await?;
    if !is_head && len > 0 {
        let mut f = File::open(target).await?;
        f.seek(SeekFrom::Start(start)).await?;
        let mut remaining = len;
        let mut buf = vec![0u8; 64 * 1024];
        while remaining > 0 {
            let want = remaining.min(buf.len() as u64) as usize;
            let n = f.read(&mut buf[..want]).await?;
            if n == 0 {
                break;
            }
            stream.write_all(&buf[..n]).await?;
            remaining -= n as u64;
        }
    }
    stream.flush().await
}

async fn run_ops(ctx: &LocalApiContext, args: &[String]) -> Result<Vec<u8>, String> {
    let current_path = std::env::var("PATH").unwrap_or_else(|_| "/usr/bin:/bin:/usr/sbin:/sbin".into());
    let enriched_path = if current_path.contains("/opt/homebrew/bin") {
        current_path
    } else {
        format!("/opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:{current_path}")
    };
    let output = Command::new(ctx.py_bin())
        .env("PATH", enriched_path)
        .arg(ctx.studio_ops())
        .args(args)
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .output()
        .await
        .map_err(|e| format!("Failed to spawn Python worker: {e}"))?;
    if !output.status.success() {
        let raw_err = String::from_utf8_lossy(&output.stderr);
        let cleaned: Vec<&str> = raw_err
            .split(|c| c == '\n' || c == '\r')
            .map(|l| l.trim())
            .filter(|l| {
                !l.is_empty()
                    && !l.contains("Sampling:")
                    && !l.contains("it/s]")
                    && !l.contains("s/it]")
            })
            .collect();
        // Surface the ACTUAL root-cause error lines at the END (skipping leading [10%] progress chatter!)
        let meaningful: Vec<&str> = cleaned
            .iter()
            .copied()
            .filter(|l| !l.starts_with('[') || l.contains("ERROR") || l.contains("Failed"))
            .collect();
        let chosen = if !meaningful.is_empty() {
            meaningful
        } else {
            cleaned
        };
        let tail_start = chosen.len().saturating_sub(4);
        let err = chosen[tail_start..].join(" | ");
        let err = if err.chars().count() > 500 {
            let skip = err.chars().count() - 500;
            err.chars().skip(skip).collect::<String>()
        } else {
            err
        };
        return Err(if err.is_empty() {
            format!("Worker exited with status {}", output.status)
        } else {
            err
        });
    }
    Ok(output.stdout)
}

async fn read_http_request(
    stream: &mut TcpStream,
) -> std::io::Result<Option<(String, String, HashMap<String, String>, Vec<u8>)>> {
    let mut raw = Vec::with_capacity(8192);
    let mut tmp = [0u8; 8192];
    let header_end;
    loop {
        let n = stream.read(&mut tmp).await?;
        if n == 0 {
            return Ok(None);
        }
        raw.extend_from_slice(&tmp[..n]);
        if let Some(pos) = raw.windows(4).position(|w| w == b"\r\n\r\n") {
            header_end = pos + 4;
            break;
        }
        if raw.len() > 64 * 1024 {
            return Err(std::io::Error::new(
                std::io::ErrorKind::InvalidData,
                "HTTP header too large",
            ));
        }
    }

    let header_str = String::from_utf8_lossy(&raw[..header_end - 4]);
    let mut lines = header_str.lines();
    let req_line = match lines.next() {
        Some(l) => l,
        None => return Ok(None),
    };
    let mut req_parts = req_line.split_whitespace();
    let method = req_parts.next().unwrap_or("GET").to_string();
    let target = req_parts.next().unwrap_or("/").to_string();

    let mut headers = HashMap::new();
    for line in lines {
        if let Some((k, v)) = line.split_once(':') {
            headers.insert(k.trim().to_lowercase(), v.trim().to_string());
        }
    }

    let content_len = headers
        .get("content-length")
        .and_then(|v| v.parse::<usize>().ok())
        .unwrap_or(0);
    let max_len = if target.starts_with("/api/books/import-pdf") {
        MAX_PDF_BODY
    } else if target.starts_with("/api/voices/upload") {
        MAX_UPLOAD_JSON_BODY
    } else {
        MAX_JSON_BODY
    };
    if content_len > max_len {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "PAYLOAD_TOO_LARGE",
        ));
    }

    let mut body = raw[header_end..].to_vec();
    while body.len() < content_len {
        let n = stream.read(&mut tmp).await?;
        if n == 0 {
            break;
        }
        body.extend_from_slice(&tmp[..n]);
    }
    body.truncate(content_len);
    Ok(Some((method, target, headers, body)))
}

fn json_str(v: &Value, key: &str, default: &str) -> String {
    v.get(key)
        .and_then(|x| {
            if let Some(s) = x.as_str() {
                Some(s.to_string())
            } else if x.is_null() {
                None
            } else {
                Some(x.to_string())
            }
        })
        .unwrap_or_else(|| default.to_string())
}

async fn handle_conn(mut stream: TcpStream, ctx: LocalApiContext) -> std::io::Result<()> {
    let (method, target, headers, body) = match read_http_request(&mut stream).await {
        Ok(Some(req)) => req,
        Ok(None) => return Ok(()),
        Err(e) if e.to_string().contains("PAYLOAD_TOO_LARGE") => {
            let cors = cors_headers(None);
            return send_json(
                &mut stream,
                "413 Payload Too Large",
                &cors,
                &json!({"error": "Uploaded payload exceeds the safety limit."}),
            )
            .await;
        }
        Err(e) => return Err(e),
    };
    let cors = cors_headers(headers.get("origin").map(|s| s.as_str()));
    if method == "OPTIONS" {
        return send_bytes(&mut stream, "204 No Content", "text/plain", &cors, "", b"", true).await;
    }

    let (pathname, qs) = target.split_once('?').unwrap_or((&target, ""));
    let query = parse_query(qs);
    let is_head = method == "HEAD";
    let range_hdr = headers.get("range").map(|s| s.as_str());

    // Static / media file routes
    if (method == "GET" || is_head) && pathname.starts_with("/api/scene-plates/") {
        let file = sanitize_name(&percent_decode(
            pathname.trim_start_matches("/api/scene-plates/"),
        ));
        let vault_path = ctx.data_dir.join("library/scene_plates").join(&file);
        let path = if vault_path.exists() {
            vault_path
        } else {
            ctx.scenes_dir().join(&file)
        };
        return send_file_range(&mut stream, &path, &cors, range_hdr, None, is_head).await;
    }

    if (method == "GET" || is_head) && pathname.starts_with("/api/media/") {
        let parts: Vec<String> = pathname
            .trim_start_matches("/api/media/")
            .split('/')
            .filter(|s| !s.is_empty())
            .map(|s| sanitize_name(&percent_decode(s)))
            .collect();
        if parts.len() >= 3 && parts[0] == "cache" && parts[1] == "voice_previews" {
            let file_path = ctx.cache_dir.join("voice_previews").join(&parts[2]);
            return send_file_range(&mut stream, &file_path, &cors, range_hdr, None, is_head).await;
        }
        if parts.len() >= 3 && (parts[0] == "exports" || parts[0] == "approvals") {
            let file_path = ctx
                .data_dir
                .join("vault")
                .join(&parts[0])
                .join(&parts[1])
                .join(&parts[2]);
            let dl = if query.get("download").map(|s| s.as_str()) == Some("1") {
                Some(parts[2].as_str())
            } else {
                None
            };
            return send_file_range(&mut stream, &file_path, &cors, range_hdr, dl, is_head).await;
        }
        return send_json(
            &mut stream,
            "404 Not Found",
            &cors,
            &json!({"error": "Invalid media path"}),
        )
        .await;
    }

    if method == "GET" && pathname == "/api/pdf-page" {
        let file = sanitize_name(query.get("file").map(|s| s.as_str()).unwrap_or(""));
        let page = query
            .get("page")
            .and_then(|s| s.parse::<u32>().ok())
            .unwrap_or(1)
            .max(1);
        let args = vec![
            "render-page".to_string(),
            "--file".to_string(),
            file,
            "--page".to_string(),
            page.to_string(),
        ];
        return match run_ops(&ctx, &args).await {
            Ok(out) => {
                let p = PathBuf::from(String::from_utf8_lossy(&out).trim());
                send_file_range(&mut stream, &p, &cors, None, None, false).await
            }
            Err(e) => send_json(&mut stream, "500 Internal Server Error", &cors, &json!({"error": e})).await,
        };
    }

    if method == "GET" && pathname == "/api/automation/progress" {
        let p = ctx.cache_dir.join("job_progress.json");
        return if let Ok(data) = tokio::fs::read(&p).await {
            send_bytes(
                &mut stream,
                "200 OK",
                "application/json; charset=utf-8",
                &cors,
                "",
                &data,
                false,
            )
            .await
        } else {
            let active = ctx.active_job.lock().ok().and_then(|g| g.clone());
            send_json(
                &mut stream,
                "200 OK",
                &cors,
                &json!({
                    "active": active.is_some(),
                    "pct": 0,
                    "stage": if active.is_some() { "Working" } else { "Idle" },
                    "detail": active.unwrap_or_default(),
                    "elapsed_sec": 0
                }),
            )
            .await
        };
    }

    // Raw PDF upload route
    if method == "POST" && pathname == "/api/books/import-pdf" {
        if body.len() < 100 || !body.starts_with(b"%PDF-") {
            return send_json(
                &mut stream,
                "400 Bad Request",
                &cors,
                &json!({"error": "Invalid PDF file header"}),
            )
            .await;
        }
        let mut safe_name = sanitize_name(query.get("file").map(|s| s.as_str()).unwrap_or("book.pdf"));
        if !safe_name.to_lowercase().ends_with(".pdf") {
            safe_name.push_str(".pdf");
        }
        let pdf_dir = ctx.data_dir.join("vault/books_pdf");
        let _ = tokio::fs::create_dir_all(&pdf_dir).await;
        tokio::fs::write(pdf_dir.join(&safe_name), &body).await?;
        let args = vec![
            "import-pdf".to_string(),
            "--file".to_string(),
            safe_name,
            "--title-en".to_string(),
            query.get("titleEn").cloned().unwrap_or_default(),
            "--title-bn".to_string(),
            query.get("titleBn").cloned().unwrap_or_default(),
            "--edition".to_string(),
            query
                .get("edition")
                .cloned()
                .unwrap_or_else(|| "Local Verified Copy".to_string()),
            "--mode".to_string(),
            query
                .get("mode")
                .cloned()
                .unwrap_or_else(|| "scanned".to_string()),
        ];
        return match run_ops(&ctx, &args).await {
            Ok(out) => {
                send_bytes(
                    &mut stream,
                    "200 OK",
                    "application/json; charset=utf-8",
                    &cors,
                    "",
                    &out,
                    false,
                )
                .await
            }
            Err(e) => send_json(&mut stream, "500 Internal Server Error", &cors, &json!({"error": e})).await,
        };
    }

    // JSON / studio_ops routes
    let parsed_body: Value = if body.is_empty() {
        json!({})
    } else {
        serde_json::from_slice(&body).unwrap_or_else(|_| json!({}))
    };

    let (args, heavy_label): (Vec<String>, Option<String>) = match (method.as_str(), pathname) {
        ("GET", "/api/vault/summary") => (vec!["summary".into()], None),
        ("GET", "/api/system/metrics") => (vec!["metrics".into()], None),
        ("GET", "/api/dedupe/scan") => (vec!["dedupe-scan".into()], None),
        ("GET", "/api/models/status") => (vec!["models-status".into()], None),
        ("GET", "/api/timeline") => (
            vec![
                "timeline-get".into(),
                "--job-id".into(),
                sanitize_name(
                    query
                        .get("jobId")
                        .map(|s| s.as_str())
                        .unwrap_or("hadith11_cinema"),
                ),
            ],
            None,
        ),
        ("GET", "/api/publish/check") => {
            let mut a = vec!["publish-check".into()];
            if query.get("verifyFb").map(|s| s.as_str()) == Some("1") {
                a.push("--verify-fb".into());
            }
            (a, None)
        }
        ("GET", "/api/system/plist") => (
            vec![
                "generate-plist".into(),
                "--hour".into(),
                query.get("hour").cloned().unwrap_or_else(|| "2".into()),
                "--minute".into(),
                query.get("minute").cloned().unwrap_or_else(|| "0".into()),
                "--count".into(),
                query.get("count").cloned().unwrap_or_else(|| "2".into()),
            ],
            None,
        ),
        ("POST", "/api/pipeline/extract-pages") => {
            let file = sanitize_name(&json_str(&parsed_body, "file", "168_riyadus_saleheen_1-4.pdf"));
            let start = json_str(&parsed_body, "startPage", "46");
            let count = json_str(&parsed_body, "count", "2");
            let label = format!("ocr:{file}:p{start}");
            (
                vec![
                    "extract-pages".into(),
                    "--file".into(),
                    file,
                    "--start".into(),
                    start,
                    "--count".into(),
                    count,
                ],
                Some(label),
            )
        }
        ("POST", "/api/hadiths/approve") => (
            vec!["approve-hadith".into(), "--id".into(), json_str(&parsed_body, "id", "")],
            None,
        ),
        ("POST", "/api/hadiths/update") => (
            vec![
                "hadith-update".into(),
                "--id".into(),
                json_str(&parsed_body, "id", ""),
                "--payload".into(),
                serde_json::to_string(&parsed_body).unwrap_or_else(|_| "{}".into()),
            ],
            None,
        ),
        ("POST", "/api/hadiths/delete") => (
            vec!["hadith-delete".into(), "--id".into(), json_str(&parsed_body, "id", "")],
            None,
        ),
        ("POST", "/api/script/generate") => (
            vec![
                "script-generate".into(),
                "--id".into(),
                json_str(&parsed_body, "id", ""),
                "--engine".into(),
                json_str(&parsed_body, "engine", "auto"),
            ],
            None,
        ),
        ("POST", "/api/script/approve") => (
            vec![
                "approval-save".into(),
                "--id".into(),
                json_str(&parsed_body, "id", ""),
                "--script".into(),
                json_str(&parsed_body, "script", ""),
                "--note".into(),
                json_str(&parsed_body, "note", ""),
            ],
            None,
        ),
        ("POST", "/api/timeline/save") => (
            vec![
                "timeline-save".into(),
                "--job-id".into(),
                sanitize_name(&json_str(&parsed_body, "jobId", "hadith11_cinema")),
                "--beats".into(),
                parsed_body
                    .get("beats")
                    .map(|b| b.to_string())
                    .unwrap_or_else(|| "[]".into()),
            ],
            None,
        ),
        ("POST", "/api/voice/save") => (
            vec![
                "voice-profile-save".into(),
                "--json".into(),
                serde_json::to_string(&parsed_body).unwrap_or_else(|_| "{}".into()),
            ],
            None,
        ),
        ("GET", "/api/voices/local") => (vec!["voices-local".into()], None),
        ("POST", "/api/voices/select") => (
            vec![
                "voices-select".into(),
                "--engine".into(),
                json_str(&parsed_body, "engine", "auto"),
                "--voice-id".into(),
                json_str(&parsed_body, "voiceId", ""),
            ],
            None,
        ),
        ("POST", "/api/voices/preview") => (
            vec![
                "voices-preview".into(),
                "--voice-id".into(),
                json_str(&parsed_body, "voiceId", "builtin:ref_male.wav"),
            ],
            None,
        ),
        ("POST", "/api/voices/upload") => (
            vec![
                "voices-upload".into(),
                "--filename".into(),
                json_str(&parsed_body, "filename", "custom_voice.wav"),
                "--data-b64".into(),
                json_str(&parsed_body, "dataB64", ""),
            ],
            None,
        ),
        ("GET", "/api/gemini/keys") => (vec!["gemini-keys-list".into()], None),
        ("POST", "/api/gemini/keys/add") => (
            vec![
                "gemini-keys-add".into(),
                "--key".into(),
                json_str(&parsed_body, "key", ""),
            ],
            None,
        ),
        ("POST", "/api/gemini/keys/remove") => (
            vec![
                "gemini-keys-remove".into(),
                "--index".into(),
                json_str(&parsed_body, "index", "-1"),
            ],
            None,
        ),
        ("POST", "/api/gemini/keys/test") => (vec!["gemini-keys-test".into()], None),
        ("GET", "/api/llm-backup/status") => (vec!["llm-backup-status".into()], None),
        ("POST", "/api/publish/draft") => (
            vec![
                "publish-draft".into(),
                "--job-id".into(),
                sanitize_name(&json_str(&parsed_body, "jobId", "")),
                "--platform".into(),
                json_str(&parsed_body, "platform", "both"),
            ],
            None,
        ),
        ("POST", "/api/publish/direct") => (
            vec![
                "publish-direct".into(),
                "--job-id".into(),
                sanitize_name(&json_str(&parsed_body, "jobId", "")),
                "--platform".into(),
                json_str(&parsed_body, "platform", "both"),
                "--mode".into(),
                json_str(&parsed_body, "mode", "draft"),
                "--title".into(),
                json_str(&parsed_body, "title", ""),
                "--description".into(),
                json_str(&parsed_body, "description", ""),
                "--comment".into(),
                json_str(&parsed_body, "comment", ""),
            ],
            None,
        ),
        ("POST", "/api/publish/connect-save") => (
            vec![
                "connect-save".into(),
                "--key".into(),
                json_str(&parsed_body, "key", ""),
                "--value".into(),
                json_str(&parsed_body, "value", ""),
            ],
            None,
        ),
        ("POST", "/api/env/save") => (
            vec![
                "env-save".into(),
                "--key".into(),
                json_str(&parsed_body, "key", ""),
                "--value".into(),
                json_str(&parsed_body, "value", ""),
            ],
            None,
        ),
        ("GET", "/api/telegram/status") => (vec!["tg-verify".into()], None),
        ("POST", "/api/telegram/discover") => (vec!["tg-discover".into()], None),
        ("POST", "/api/telegram/test") => {
            let mut a = vec!["tg-test-msg".into()];
            let t = json_str(&parsed_body, "text", "");
            if !t.is_empty() {
                a.push("--text".into());
                a.push(t);
            }
            (a, None)
        }
        ("POST", "/api/telegram/backup") => (vec!["tg-backup".into()], None),
        ("POST", "/api/telegram/send-export") => (
            vec![
                "tg-send-export".into(),
                "--job-id".into(),
                sanitize_name(&json_str(&parsed_body, "jobId", "")),
            ],
            None,
        ),
        ("GET", "/api/daily-plan") => (vec!["daily-plan".into()], None),
        ("POST", "/api/daily-plan/refresh") => (vec!["daily-plan-refresh".into()], None),
        ("GET", "/api/automation/status") => (vec!["auto-status".into()], None),
        ("POST", "/api/automation/start") => {
            let mut a = vec![
                "auto-start".into(),
                "--count".into(),
                json_str(&parsed_body, "count", "10"),
            ];
            if parsed_body.get("sendTelegram").and_then(|v| v.as_bool()) == Some(false) {
                a.push("--no-telegram".into());
            }
            if parsed_body.get("backupDb").and_then(|v| v.as_bool()) == Some(false) {
                a.push("--no-backup".into());
            }
            (a, None)
        }
        ("POST", "/api/automation/pause") => (vec!["auto-pause".into()], None),
        ("POST", "/api/automation/schedule") => (
            vec![
                "auto-install-schedule".into(),
                "--hour".into(),
                json_str(&parsed_body, "hour", "2"),
                "--minute".into(),
                json_str(&parsed_body, "minute", "0"),
                "--count".into(),
                json_str(&parsed_body, "count", "10"),
            ],
            None,
        ),
        ("POST", "/api/automation/unschedule") => (vec!["auto-remove-schedule".into()], None),
        ("POST", "/api/exports/delete") => (
            vec![
                "delete-export".into(),
                "--job-id".into(),
                sanitize_name(&json_str(&parsed_body, "jobId", "")),
            ],
            None,
        ),
        ("POST", "/api/exports/cleanup") => (vec!["cleanup-exports".into()], None),
        ("GET", "/api/indexer/status") => {
            let mut a = vec!["indexer-status".into()];
            if let Some(f) = query.get("file").filter(|s| !s.is_empty()) {
                a.push("--file".into());
                a.push(sanitize_name(f));
            }
            (a, None)
        }
        ("POST", "/api/indexer/start") => {
            let mut a = vec![
                "indexer-start".into(),
                "--file".into(),
                sanitize_name(&json_str(&parsed_body, "file", "168_riyadus_saleheen_1-4.pdf")),
                "--max-pages".into(),
                json_str(&parsed_body, "maxPages", "20"),
            ];
            let sp = json_str(&parsed_body, "startPage", "");
            if !sp.is_empty() && sp != "0" && sp != "null" {
                a.push("--start".into());
                a.push(sp);
            }
            (a, None)
        }
        ("POST", "/api/indexer/pause") => (
            vec![
                "indexer-pause".into(),
                "--file".into(),
                sanitize_name(&json_str(&parsed_body, "file", "168_riyadus_saleheen_1-4.pdf")),
            ],
            None,
        ),
        ("POST", "/api/system/open") => (
            vec!["open-path".into(), "--path".into(), json_str(&parsed_body, "path", "")],
            None,
        ),
        ("POST", "/api/system/clean-cache") => (vec!["clean-cache".into()], None),
        ("POST", "/api/system/free-ram") => (vec!["free-ram".into()], None),
        ("POST", "/api/system/backup-db") => (vec!["backup-db".into()], None),
        ("POST", "/api/lexicon/save") => (
            vec![
                "lexicon-save".into(),
                "--source".into(),
                json_str(&parsed_body, "source", ""),
                "--spoken".into(),
                json_str(&parsed_body, "spoken_bn", ""),
                "--category".into(),
                json_str(&parsed_body, "category", "custom"),
                "--pause".into(),
                json_str(&parsed_body, "pause_after_ms", "120"),
            ],
            None,
        ),
        ("POST", "/api/lexicon/delete") => (
            vec!["lexicon-delete".into(), "--source".into(), json_str(&parsed_body, "source", "")],
            None,
        ),
        ("POST", "/api/settings/save") => (
            vec![
                "settings-save".into(),
                "--key".into(),
                json_str(&parsed_body, "key", ""),
                "--value".into(),
                json_str(&parsed_body, "value", ""),
            ],
            None,
        ),
        ("POST", "/api/automation/one-click-reel") => {
            let id = json_str(&parsed_body, "id", "");
            let mut a = vec!["one-click-reel".into(), "--id".into(), id.clone()];
            if parsed_body
                .get("forceVoice")
                .and_then(|v| v.as_bool())
                .unwrap_or(false)
            {
                a.push("--force-voice".into());
            }
            (a, Some(format!("render:{id}")))
        }
        _ => {
            return send_json(
                &mut stream,
                "404 Not Found",
                &cors,
                &json!({"error": format!("Unknown local API route: {pathname}")}),
            )
            .await;
        }
    };

    if let Some(label) = heavy_label.as_ref() {
        let busy = {
            let mut guard = ctx.active_job.lock().unwrap();
            if let Some(cur) = guard.as_ref() {
                Some(cur.clone())
            } else {
                *guard = Some(label.clone());
                None
            }
        };
        if let Some(cur) = busy {
            return send_json(
                &mut stream,
                "409 Conflict",
                &cors,
                &json!({"error": format!("Busy running: {cur}")}),
            )
            .await;
        }
    }

    let res = run_ops(&ctx, &args).await;

    if heavy_label.is_some() {
        if let Ok(mut guard) = ctx.active_job.lock() {
            *guard = None;
        }
    }

    match res {
        Ok(out) => {
            send_bytes(
                &mut stream,
                "200 OK",
                "application/json; charset=utf-8",
                &cors,
                "",
                &out,
                false,
            )
            .await
        }
        Err(e) => {
            send_json(&mut stream, "500 Internal Server Error", &cors, &json!({"error": e})).await
        }
    }
}
