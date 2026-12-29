//! A small HTTP client: fixed limits everywhere, redirects, chunked replies, station titles.
use std::io::{self, BufRead, BufReader, Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

// Old kernels repeat a lost first packet after about 3 and 9 seconds.
const CONNECT: Duration = Duration::from_secs(12);
const SILENCE: Duration = Duration::from_secs(12);
const MAX_LINE: u64 = 8 * 1024;
const MAX_HEADERS: usize = 100;
const MAX_TITLE: usize = 160;

pub fn bad(text: impl Into<String>) -> io::Error {
    io::Error::new(io::ErrorKind::Other, text.into())
}

enum Body {
    /// Until the server closes, or a known number of bytes.
    Plain(BufReader<TcpStream>, Option<u64>),
    Chunked { inner: BufReader<TcpStream>, left: u64, first: bool, done: bool },
    /// HTTPS: the system's curl does the encryption.
    Curl(Child),
}

/// Titles sent between the audio: after every `every` bytes come one length byte and
/// 16 times that many bytes of text. They must not reach the decoder.
struct Titles {
    every: u64,
    left: u64,
    new: Option<String>,
}

pub struct Response {
    body: Body,
    titles: Option<Titles>,
    pub url: String,
    pub content_type: String,
}

impl Response {
    /// True if the end of the data really is the end, not a dropped live stream.
    pub fn finite(&self) -> bool {
        matches!(self.body, Body::Plain(_, Some(_)) | Body::Curl(_))
    }

    /// A title that arrived with the last read; it belongs to the audio of that read.
    pub fn take_title(&mut self) -> Option<String> {
        self.titles.as_mut()?.new.take()
    }
}

/// The text of StreamTitle='...'; in a title block. Empty if the station cleared it.
fn title(block: &[u8]) -> Option<String> {
    let block = block.split(|b| *b == 0).next().unwrap_or(block);
    // Stations that do not send UTF-8 use Latin-1.
    let text = match std::str::from_utf8(block) {
        Ok(t) => t.to_string(),
        Err(_) => block.iter().map(|b| *b as char).collect(),
    };
    let rest = &text[text.find("StreamTitle='")? + 13..];
    let end = rest.find("';").or_else(|| rest.rfind('\'')).unwrap_or(rest.len());
    let clean: String = rest[..end].chars().map(|c| if c.is_control() { ' ' } else { c }).collect();
    Some(clean.trim_matches(|c| c == ' ' || c == '-').chars().take(MAX_TITLE).collect())
}

/// A read timeout is reported as "try again", which says little in a log.
fn silence(e: io::Error) -> io::Error {
    match e.kind() {
        io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut => bad("no data for 12 seconds"),
        _ => e,
    }
}

fn line(r: &mut BufReader<TcpStream>) -> io::Result<String> {
    let mut raw = Vec::new();
    let n = r.by_ref().take(MAX_LINE).read_until(b'\n', &mut raw).map_err(silence)?;
    if n == 0 {
        return Err(io::ErrorKind::UnexpectedEof.into());
    }
    if raw.last() != Some(&b'\n') {
        return Err(bad("header line too long"));
    }
    Ok(String::from_utf8_lossy(&raw).trim_end().to_string())
}

impl Read for Response {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let Some(t) = &mut self.titles else { return self.body.read(buf) };
        if t.left == 0 {
            let mut size = [0];
            self.body.read_exact(&mut size)?;
            let mut block = vec![0; size[0] as usize * 16];
            self.body.read_exact(&mut block)?;
            t.left = t.every;
            t.new = title(&block).or(t.new.take());
        }
        let max = (buf.len() as u64).min(t.left) as usize;
        let n = self.body.read(&mut buf[..max])?;
        t.left -= n as u64;
        Ok(n)
    }
}

impl Read for Body {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        if buf.is_empty() {
            return Ok(0);
        }
        match self {
            Body::Plain(r, None) => r.read(buf).map_err(silence),
            Body::Plain(_, Some(0)) => Ok(0),
            Body::Plain(r, Some(left)) => {
                let max = (buf.len() as u64).min(*left) as usize;
                let n = r.read(&mut buf[..max])?;
                if n == 0 {
                    return Err(io::ErrorKind::UnexpectedEof.into());
                }
                *left -= n as u64;
                Ok(n)
            }
            Body::Chunked { inner, left, first, done } => {
                if *done {
                    return Ok(0);
                }
                if *left == 0 {
                    if !*first {
                        line(inner)?;
                    }
                    *first = false;
                    let size = line(inner)?;
                    let size = size.split(';').next().unwrap_or("").trim();
                    *left = u64::from_str_radix(size, 16).map_err(|_| bad("bad chunk size"))?;
                    if *left == 0 {
                        *done = true;
                        return Ok(0);
                    }
                }
                let max = (buf.len() as u64).min(*left) as usize;
                let n = inner.read(&mut buf[..max])?;
                if n == 0 {
                    return Err(io::ErrorKind::UnexpectedEof.into());
                }
                *left -= n as u64;
                Ok(n)
            }
            Body::Curl(child) => {
                let n = child.stdout.as_mut().unwrap().read(buf)?;
                if n == 0 && !child.wait()?.success() {
                    return Err(bad("curl failed"));
                }
                Ok(n)
            }
        }
    }
}

impl Drop for Response {
    fn drop(&mut self) {
        if let Body::Curl(child) = &mut self.body {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

/// Splits "http://host:port/path" into host, port and path.
fn split(url: &str) -> io::Result<(&str, u16, &str)> {
    let rest = url.strip_prefix("http://").ok_or_else(|| bad("not an http address"))?;
    let rest = rest.split('#').next().unwrap_or("");
    let at = rest.find(|c| c == '/' || c == '?').unwrap_or(rest.len());
    let (host, path) = rest.split_at(at);
    let (name, port) = match host.rsplit_once(':') {
        Some((name, port)) => (name, port.parse().map_err(|_| bad("bad port"))?),
        None => (host, 80),
    };
    if name.is_empty() || url.bytes().any(|b| b <= b' ' || b == 127) {
        return Err(bad("bad address"));
    }
    Ok((name, port, path))
}

/// Full address of a link found in `base`.
pub fn join(base: &str, link: &str) -> String {
    if link.contains("://") {
        return link.to_string();
    }
    let scheme = base.find("://").map_or(0, |i| i + 3);
    if let Some(rest) = link.strip_prefix("//") {
        return format!("{}{}", &base[..scheme], rest);
    }
    let base = base.split(|c| c == '?' || c == '#').next().unwrap_or(base);
    let root = base[scheme..].find('/').map_or(base.len(), |i| scheme + i);
    if link.starts_with('/') {
        return format!("{}{}", &base[..root], link);
    }
    let dir = base[root..].rfind('/').map_or(base.len(), |i| root + i);
    format!("{}/{}", &base[..dir], link)
}

fn connect(host: &str, port: u16) -> io::Result<TcpStream> {
    let mut last = bad("no address found");
    for addr in (host, port).to_socket_addrs()?.take(3) {
        match TcpStream::connect_timeout(&addr, CONNECT) {
            Ok(s) => {
                s.set_read_timeout(Some(SILENCE))?;
                s.set_write_timeout(Some(SILENCE))?;
                return Ok(s);
            }
            Err(e) => last = e,
        }
    }
    Err(last)
}

fn curl(url: &str) -> io::Result<Response> {
    let mut cmd = Command::new("curl");
    cmd.args(["-fsSL", "-A", "KindleRadio/1.0 (Podcast)", "--connect-timeout", "8", "--speed-limit", "100", "--speed-time", "12", "--", url])
        .stdin(Stdio::null())
        .stdout(Stdio::piped());
    crate::sys::die_with_parent(&mut cmd);
    let child = cmd.spawn()?;
    Ok(Response { body: Body::Curl(child), titles: None, url: url.to_string(), content_type: String::new() })
}

pub fn get(url: &str) -> io::Result<Response> {
    let mut url = url.to_string();
    for _ in 0..6 {
        if url.starts_with("https://") {
            return curl(&url);
        }
        let (host, port, path) = split(&url)?;
        let slash = if path.starts_with('/') { "" } else { "/" };
        let shown = if port == 80 { host.to_string() } else { format!("{host}:{port}") };
        let mut stream = connect(host, port)?;
        // One write: some servers only look at the first packet.
        let request = format!(
            "GET {slash}{path} HTTP/1.1\r\nHost: {shown}\r\nUser-Agent: KindleRadio/1.0\r\nAccept: */*\r\nIcy-MetaData: 1\r\nConnection: close\r\n\r\n"
        );
        stream.write_all(request.as_bytes())?;
        let mut r = BufReader::with_capacity(8 * 1024, stream);
        let first = line(&mut r)?;
        let code: u16 = first.split_whitespace().nth(1).and_then(|c| c.parse().ok()).ok_or_else(|| bad("not an HTTP reply"))?;
        let (mut length, mut chunked, mut location, mut kind) = (None, false, None, String::new());
        let mut every = 0;
        for n in 0.. {
            if n == MAX_HEADERS {
                return Err(bad("too many headers"));
            }
            let l = line(&mut r)?;
            if l.is_empty() {
                break;
            }
            let Some((name, value)) = l.split_once(':') else { continue };
            let value = value.trim();
            match name.trim().to_ascii_lowercase().as_str() {
                "content-length" => length = value.parse().ok(),
                "transfer-encoding" => chunked = value.to_ascii_lowercase().contains("chunked"),
                "location" => location = Some(value.to_string()),
                "content-type" => kind = value.to_ascii_lowercase(),
                "icy-metaint" => every = value.parse().unwrap_or(0),
                _ => {}
            }
        }
        match (code, location) {
            (301 | 302 | 303 | 307 | 308, Some(to)) => url = join(&url, &to),
            (200, _) => {
                let body = if chunked {
                    Body::Chunked { inner: r, left: 0, first: true, done: false }
                } else {
                    Body::Plain(r, length)
                };
                let titles = (every > 0).then(|| Titles { every, left: every, new: None });
                return Ok(Response { body, titles, url, content_type: kind });
            }
            _ => return Err(bad(format!("server answered {code}"))),
        }
    }
    Err(bad("too many redirects"))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn titles() {
        let of = |b: &[u8]| title(b);
        assert_eq!(of(b"StreamTitle='William Byrd - Earle of Oxford's Marche';StreamUrl='x';\0\0").unwrap(), "William Byrd - Earle of Oxford's Marche");
        assert_eq!(of("StreamTitle=' - \u{5929}\u{4f7f}';".as_bytes()).unwrap(), "\u{5929}\u{4f7f}");
        assert_eq!(of(b"StreamTitle='Ma m\xe8re l'oye';").unwrap(), "Ma m\u{e8}re l'oye");
        assert_eq!(of(b"StreamTitle='';").unwrap(), "");
        assert_eq!(of(b"StreamTitle='cut off").unwrap(), "cut off");
        assert_eq!(of(b"StreamTitle='a\r\nb';").unwrap(), "a  b");
        assert_eq!(of(format!("StreamTitle='{}';", "\u{5929}".repeat(500)).as_bytes()).unwrap().chars().count(), MAX_TITLE);
        assert_eq!(of(b"StreamUrl='x';"), None);
        assert_eq!(of(b""), None);
    }

    #[test]
    fn addresses() {
        assert_eq!(split("http://a.b:81/x?y").unwrap(), ("a.b", 81, "/x?y"));
        assert_eq!(split("http://a.b").unwrap(), ("a.b", 80, ""));
        assert!(split("http://a.b/x y").is_err());
        assert!(split("ftp://a").is_err());
        let base = "http://h:8/live/a/index.m3u8?k=/1";
        assert_eq!(join(base, "s.ts?x"), "http://h:8/live/a/s.ts?x");
        assert_eq!(join(base, "/s.ts"), "http://h:8/s.ts");
        assert_eq!(join(base, "//c/s.ts"), "http://c/s.ts");
        assert_eq!(join(base, "https://c/s.ts"), "https://c/s.ts");
        assert_eq!(join("http://h", "s"), "http://h/s");
    }
}
