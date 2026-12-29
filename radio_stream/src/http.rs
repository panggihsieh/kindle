//! A small HTTP client: fixed limits everywhere, redirects, chunked replies.
use std::io::{self, BufRead, BufReader, Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::process::{Child, Command, Stdio};
use std::time::Duration;

const CONNECT: Duration = Duration::from_secs(8);
const SILENCE: Duration = Duration::from_secs(12);
const MAX_LINE: u64 = 8 * 1024;
const MAX_HEADERS: usize = 100;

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

pub struct Response {
    body: Body,
    pub url: String,
    pub content_type: String,
}

impl Response {
    /// True if the end of the data really is the end, not a dropped live stream.
    pub fn finite(&self) -> bool {
        matches!(self.body, Body::Plain(_, Some(_)) | Body::Curl(_))
    }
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
        if buf.is_empty() {
            return Ok(0);
        }
        match &mut self.body {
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
    Ok(Response { body: Body::Curl(child), url: url.to_string(), content_type: String::new() })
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
            "GET {slash}{path} HTTP/1.1\r\nHost: {shown}\r\nUser-Agent: KindleRadio/1.0\r\nAccept: */*\r\nConnection: close\r\n\r\n"
        );
        stream.write_all(request.as_bytes())?;
        let mut r = BufReader::with_capacity(8 * 1024, stream);
        let first = line(&mut r)?;
        let code: u16 = first.split_whitespace().nth(1).and_then(|c| c.parse().ok()).ok_or_else(|| bad("not an HTTP reply"))?;
        let (mut length, mut chunked, mut location, mut kind) = (None, false, None, String::new());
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
                return Ok(Response { body, url, content_type: kind });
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
