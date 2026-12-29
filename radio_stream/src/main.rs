//! Radio player for the Kindle calendar, started by radio.sh:
//!
//!   radio-stream <address> <status file> [volume 0.0-1.0]
//! The current title goes to <status file>.title in percent-encoding.
//!
//!   radio-stream --check      prints "ok" if this system can run it
//!
//! Downloads a station into a small buffer and feeds the system's own decoder
//! (gst-launch-0.10). Every buffer has a fixed limit, and the limit shrinks when the
//! Kindle runs short of memory. If memory keeps falling the radio stops, so that the
//! clock page keeps running.
//!
//! Exit codes: 0 finished, 1 station failed, 2 wrong use, 4 decoder stopped,
//! 75 not enough memory, 76 decoder used too much memory.
mod buffer;
mod hls;
mod http;
mod sys;

use buffer::Buffer;
use std::env;
use std::io::{self, Read, Write};
use std::process::{exit, Child, Command, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

const KB: usize = 1024;
const STACK: usize = 256 * KB;
const PREBUFFER: usize = 24 * KB;
/// Seconds until the decoder has loaded; memory is compared with that moment.
const SETTLE: u64 = 10;
/// Little available memory (KB). Normal on some systems, so only a further fall counts.
const LOW: u64 = 6 * 1024;
/// The decoder normally needs far less than this (KB).
const MAX_DECODER: u64 = 48 * 1024;
const MAX_RETRIES: u32 = 6;

/// Download buffer for the memory that is left: about 30 s at best, 4 s when it is tight.
fn buffer_limit(available_kb: u64) -> usize {
    match available_kb / 1024 {
        0..=15 => 64 * KB,
        16..=31 => 128 * KB,
        32..=47 => 256 * KB,
        _ => 512 * KB,
    }
}

/// True if memory is low and has at least halved since playing settled.
fn running_out(free: u64, settled: u64) -> bool {
    free < LOW && free < settled / 2
}

/// True if the decoder is big and has at least doubled since playing settled.
fn leaking(used: u64, settled: u64) -> bool {
    used > MAX_DECODER && used > settled.saturating_mul(2)
}

fn available() -> u64 {
    let path = env::var("RADIO_MEMINFO").unwrap_or_else(|_| "/proc/meminfo".into());
    // Unknown is treated as "enough": never block playing because of a missing figure.
    std::fs::read_to_string(path).ok().and_then(|s| sys::available(&s)).unwrap_or(u64::MAX / 2)
}

/// Downloads once. Ok(true): the recording is complete. Ok(false): a live stream closed.
fn download(url: &str, buffer: &Buffer) -> io::Result<bool> {
    if url.split('?').next().unwrap_or("").ends_with(".m3u8") {
        return hls::run(url, &mut |b| buffer.push(b)).map(|_| true);
    }
    let mut r = http::get(url)?;
    if r.content_type.starts_with("text/") {
        return Err(http::bad("the address is a web page, not a station"));
    }
    let mut buf = [0u8; 8 * KB];
    loop {
        let n = r.read(&mut buf)?;
        if let Some(title) = r.take_title() {
            buffer.title(title);
        }
        if n == 0 {
            return Ok(r.finite());
        }
        buffer.push(&buf[..n]);
    }
}

/// Only letters, digits, "-", "." and "%": safe in a shell script and in the page.
fn encode(text: &str) -> String {
    text.bytes()
        .map(|b| if b.is_ascii_alphanumeric() || b == b'-' || b == b'.' { (b as char).to_string() } else { format!("%{b:02X}") })
        .collect()
}

/// Keeps a station coming in, reconnecting a limited number of times.
fn fetch(url: &str, buffer: &Buffer, reconnects: &AtomicU32, failure: &Mutex<Option<String>>) {
    let mut tries = 0;
    loop {
        let before = buffer.stats().2;
        let started = Instant::now();
        let result = download(url, buffer);
        let received = buffer.stats().2 - before;
        let why = match result {
            Ok(true) => break,
            Ok(false) => "stream closed".to_string(),
            Err(e) => e.to_string(),
        };
        if received > 64 * KB as u64 && started.elapsed() > Duration::from_secs(10) {
            tries = 0;
        }
        tries += 1;
        eprintln!("radio-stream: {why} (try {tries}, {} KB received)", received / 1024);
        // A station that never played fails at once, so the page can pick another.
        if buffer.stats().2 == 0 || tries >= MAX_RETRIES {
            *failure.lock().unwrap() = Some(why);
            break;
        }
        reconnects.fetch_add(1, Ordering::Relaxed);
        thread::sleep(Duration::from_secs(1 << (tries - 1).min(3)));
    }
    buffer.end();
}

fn start_decoder(volume: Option<&str>) -> io::Result<Child> {
    let program = env::var("RADIO_DECODER").unwrap_or_else(|_| "gst-launch-0.10".into());
    let mut line = String::from(
        "fdsrc fd=0 ! queue max-size-bytes=65536 max-size-buffers=0 max-size-time=0 ! decodebin ! audioconvert ! audioresample",
    );
    if let Some(v) = volume {
        line += &format!(" ! volume volume={v}");
    }
    line += " ! alsasink";
    let mut cmd = Command::new(program);
    cmd.args(line.split(' ')).stdin(Stdio::piped());
    sys::die_with_parent(&mut cmd);
    cmd.spawn()
}

fn stop(mut decoder: Option<Child>, code: i32, why: &str) -> ! {
    if let Some(d) = &mut decoder {
        let _ = d.kill();
        let _ = d.wait();
    }
    eprintln!("radio-stream: {why}");
    exit(code)
}

fn spawn(name: &str, work: impl FnOnce() + Send + 'static) {
    if let Err(e) = thread::Builder::new().name(name.into()).stack_size(STACK).spawn(work) {
        stop(None, 75, &format!("cannot start a thread: {e}"));
    }
}

/// Uses everything the player relies on, without network or sound.
fn check() -> ! {
    let b = Arc::new(Buffer::new(20_000));
    let c = b.clone();
    spawn("check", move || {
        c.push(&[1; 50_000]);
        c.end();
    });
    b.wait_for(1_000, Duration::from_millis(500));
    let mut n = 0;
    while let Some(part) = b.pop() {
        n += part.len();
    }
    let mut cmd = Command::new("cat");
    cmd.stdin(Stdio::piped()).stdout(Stdio::piped());
    sys::die_with_parent(&mut cmd);
    let echo = cmd.spawn().and_then(|mut child| {
        child.stdin.take().unwrap().write_all(b"ok")?;
        child.wait_with_output()
    });
    if n == 50_000 && matches!(&echo, Ok(o) if o.stdout == b"ok") && http_check().is_ok() {
        println!("ok");
        exit(0);
    }
    exit(1)
}

/// A reply from ourselves shows that this kernel supports the network calls used.
fn http_check() -> io::Result<()> {
    let server = std::net::TcpListener::bind(("127.0.0.1", 0))?;
    let port = server.local_addr()?.port();
    let mut socket = std::net::TcpStream::connect_timeout(&([127, 0, 0, 1], port).into(), Duration::from_secs(2))?;
    socket.set_read_timeout(Some(Duration::from_secs(1)))?;
    socket.write_all(b"x")
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.first().map(String::as_str) == Some("--check") {
        check();
    }
    if !(2..=3).contains(&args.len()) {
        eprintln!("usage: radio-stream <address> <status file> [volume]");
        exit(2);
    }
    let (url, status) = (args[0].clone(), args[1].clone());
    sys::yield_to_the_page();
    let mut free = available();
    if free < LOW {
        eprintln!("radio-stream: starting with only {free} KB of memory left");
    }

    let buffer = Arc::new(Buffer::new(buffer_limit(free)));
    let reconnects = Arc::new(AtomicU32::new(0));
    let failure = Arc::new(Mutex::new(None));
    {
        let (b, r, f) = (buffer.clone(), reconnects.clone(), failure.clone());
        spawn("fetch", move || fetch(&url, &b, &r, &f));
    }
    // Start the decoder only when there is something to decode.
    buffer.wait_for(1, Duration::from_secs(60));
    buffer.wait_for(PREBUFFER, Duration::from_secs(4));
    if buffer.stats().2 == 0 {
        stop(None, 1, "no sound received");
    }
    let mut decoder = match start_decoder(args.get(2).map(String::as_str)) {
        Ok(d) => d,
        Err(e) => stop(None, 4, &format!("cannot start the decoder: {e}")),
    };
    {
        let (b, mut input) = (buffer.clone(), decoder.stdin.take().unwrap());
        spawn("feed", move || {
            while let Some(part) = b.pop() {
                if input.write_all(&part).is_err() {
                    break;
                }
            }
        });
    }

    let pid = decoder.id().to_string();
    let (mut seconds, mut low, mut lowest, mut most) = (0u64, 0, free, 0);
    let mut settled = None;
    let mut title = String::new();
    loop {
        thread::sleep(Duration::from_secs(1));
        seconds += 1;
        if let Ok(Some(result)) = decoder.try_wait() {
            if let Some(why) = failure.lock().unwrap().take() {
                stop(None, 1, &why);
            }
            // Success is only the end of a complete recording.
            if result.success() && buffer.stats().0 == 0 {
                stop(None, 0, "finished");
            }
            stop(None, 4, &format!("decoder stopped: {result}"));
        }
        if let Some(new) = buffer.title_due().filter(|t| *t != title) {
            title = new;
            // Written aside first, so radio.sh never reads half a title.
            let part = format!("{status}.part");
            if std::fs::write(&part, encode(&title) + "\n").is_ok() {
                let _ = std::fs::rename(&part, format!("{status}.title"));
            }
        }
        free = available();
        lowest = lowest.min(free);
        buffer.set_cap(buffer_limit(free));
        let decoder_kb = sys::used_by(&pid);
        most = most.max(decoder_kb);
        if seconds == SETTLE {
            settled = Some((free, decoder_kb));
        }
        let (free_then, decoder_then) = settled.unwrap_or((0, u64::MAX));
        if leaking(decoder_kb, decoder_then) {
            stop(Some(decoder), 76, &format!("decoder used {decoder_kb} KB"));
        }
        // A single low reading can be a short peak.
        low = if running_out(free, free_then) { low + 1 } else { 0 };
        if low >= 3 {
            stop(Some(decoder), 75, &format!("stopped, only {free} KB of memory left"));
        }
        if seconds % 5 == 1 {
            let (len, cap, total) = buffer.stats();
            let _ = std::fs::write(
                &status,
                format!(
                    "play={seconds}s free={free}K lowest={lowest}K decoder={decoder_kb}K max={most}K self={}K buffer={}/{}K received={}K reconnects={}\n",
                    sys::used_by("self"), len / KB, cap / KB, total / 1024, reconnects.load(Ordering::Relaxed)
                ),
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_real_shortage_stops_the_radio() {
        assert!(!running_out(3_000, 4_000)); // always low, but steady
        assert!(!running_out(20_000, 90_000)); // fell, but enough left
        assert!(running_out(3_000, 9_000));
        assert!(!leaking(60_000, 50_000));
        assert!(leaking(60_000, 20_000));
    }

    #[test]
    fn titles_are_harmless_in_scripts() {
        assert_eq!(encode("A-b.9 \u{5929}"), "A-b.9%20%E5%A4%A9");
        let nasty = encode("');alert(1)//$(reboot)`x`\\\"\n</script>");
        assert!(nasty.bytes().all(|b| b.is_ascii_alphanumeric() || b"-.%".contains(&b)), "{nasty}");
    }

    #[test]
    fn less_memory_means_a_smaller_buffer() {
        let sizes: Vec<_> = [100, 40, 20, 9].iter().map(|mb| buffer_limit(mb * 1024) / KB).collect();
        assert_eq!(sizes, [512, 256, 128, 64]);
    }
}
