//! Segmented (HLS) stations: follows the playlist and keeps only the audio bytes.
use crate::http::{self, bad};
use std::io::{self, Read};
use std::thread::sleep;
use std::time::{Duration, Instant};

const MAX_LIST: u64 = 256 * 1024;
const STALE: Duration = Duration::from_secs(40);
const PACKET: usize = 188;

#[derive(Default, Debug, PartialEq)]
pub struct Playlist {
    pub variants: Vec<(u64, String)>,
    pub first: u64,
    pub target: u64,
    pub parts: Vec<String>,
    pub ended: bool,
}

pub fn parse(text: &str) -> io::Result<Playlist> {
    if !text.trim_start_matches('\u{feff}').starts_with("#EXTM3U") {
        return Err(bad("not a playlist"));
    }
    let mut p = Playlist { target: 6, ..Default::default() };
    let mut bandwidth = None;
    for l in text.lines().map(str::trim).filter(|l| !l.is_empty()) {
        if let Some(v) = l.strip_prefix("#EXT-X-STREAM-INF:") {
            bandwidth = Some(
                v.split(',').find_map(|a| a.trim().strip_prefix("BANDWIDTH=")).and_then(|b| b.parse().ok()).unwrap_or(u64::MAX),
            );
        } else if let Some(v) = l.strip_prefix("#EXT-X-MEDIA-SEQUENCE:") {
            p.first = v.trim().parse().map_err(|_| bad("bad playlist number"))?;
        } else if let Some(v) = l.strip_prefix("#EXT-X-TARGETDURATION:") {
            p.target = v.trim().parse().unwrap_or(6);
        } else if l.starts_with("#EXT-X-ENDLIST") {
            p.ended = true;
        } else if l.starts_with("#EXT-X-KEY:") && !l.contains("METHOD=NONE") {
            return Err(bad("encrypted station"));
        } else if l.starts_with("#EXT-X-MAP:") {
            return Err(bad("unsupported segment format"));
        } else if !l.starts_with('#') {
            match bandwidth.take() {
                Some(b) => p.variants.push((b, l.to_string())),
                None => p.parts.push(l.to_string()),
            }
        }
    }
    Ok(p)
}

/// Takes the first audio track out of an MPEG transport stream, one packet at a time.
#[derive(Default)]
pub struct Demux {
    packet: Vec<u8>,
    pid: Option<u16>,
    /// None until the first bytes show whether this is a transport stream.
    ts: Option<bool>,
}

impl Demux {
    pub fn new_segment(&mut self) {
        self.packet.clear();
        self.ts = None;
    }

    pub fn feed(&mut self, mut data: &[u8], out: &mut dyn FnMut(&[u8])) {
        if data.is_empty() {
            return;
        }
        // Some stations send plain AAC or MP3 segments: pass those on unchanged.
        if !*self.ts.get_or_insert(data[0] == 0x47) {
            return out(data);
        }
        while !data.is_empty() {
            if self.packet.is_empty() {
                match data.iter().position(|&b| b == 0x47) {
                    Some(at) => data = &data[at..],
                    None => return,
                }
            }
            let n = data.len().min(PACKET - self.packet.len());
            self.packet.extend_from_slice(&data[..n]);
            data = &data[n..];
            if self.packet.len() == PACKET {
                if let Some(at) = self.audio_start() {
                    out(&self.packet[at..]);
                }
                self.packet.clear();
            }
        }
    }

    fn audio_start(&mut self) -> Option<usize> {
        let p = &self.packet;
        let id = u16::from(p[1] & 0x1f) << 8 | u16::from(p[2]);
        if p[1] & 0x80 != 0 || self.pid.map_or(false, |pid| pid != id) {
            return None;
        }
        let mut at = match p[3] >> 4 & 3 {
            1 => 4,
            3 => 5 + p[4] as usize,
            _ => return None,
        };
        if p[1] & 0x40 != 0 {
            // A new audio unit starts here, with its own header.
            let head = p.get(at..at + 9)?;
            if head[..3] != [0, 0, 1] || !(0xc0..=0xdf).contains(&head[3]) {
                return None;
            }
            self.pid = Some(id);
            at += 9 + head[8] as usize;
        }
        (self.pid.is_some() && at < PACKET).then_some(at)
    }
}

fn fetch_list(url: &str) -> io::Result<(String, Playlist)> {
    let r = http::get(url)?;
    let base = r.url.clone();
    let mut raw = Vec::new();
    r.take(MAX_LIST).read_to_end(&mut raw)?;
    Ok((base, parse(&String::from_utf8_lossy(&raw))?))
}

/// The segments are also served over plain HTTP, which this old system handles best.
fn plain(url: String) -> String {
    match url.strip_prefix("https://") {
        Some(rest) => format!("http://{rest}"),
        None => url,
    }
}

/// Plays until the station ends (Ok) or stops working (Err).
pub fn run(url: &str, out: &mut dyn FnMut(&[u8])) -> io::Result<()> {
    let mut list = url.to_string();
    let mut next: Option<u64> = None;
    let mut demux = Demux::default();
    let mut fresh = Instant::now();
    let mut variants = 0;
    let mut buf = [0u8; 8 * 1024];
    loop {
        let (base, p) = match fetch_list(&list) {
            Ok(found) => found,
            Err(e) if next.is_none() || fresh.elapsed() > STALE => return Err(e),
            Err(_) => {
                sleep(Duration::from_secs(2));
                continue;
            }
        };
        // Lowest quality first: less data and less work for the decoder.
        if let Some((_, link)) = p.variants.iter().min_by_key(|v| v.0) {
            variants += 1;
            if variants > 3 {
                return Err(bad("playlist loop"));
            }
            list = plain(http::join(&base, link));
            continue;
        }
        let end = p.first + p.parts.len() as u64;
        let mut from = next.unwrap_or(if p.ended { p.first } else { end.saturating_sub(3) });
        if from > end {
            from = end.saturating_sub(3); // the station restarted its numbering
        }
        let from = from.max(p.first);
        for (i, link) in p.parts.iter().enumerate() {
            let number = p.first + i as u64;
            if number < from {
                continue;
            }
            next = Some(number + 1);
            demux.new_segment();
            let mut got = 0;
            // A broken segment is skipped; the next one usually works.
            if let Ok(mut r) = http::get(&plain(http::join(&base, link))) {
                while let Ok(n) = r.read(&mut buf) {
                    if n == 0 {
                        break;
                    }
                    got += n;
                    demux.feed(&buf[..n], out);
                }
            }
            if got > 0 {
                fresh = Instant::now();
            }
        }
        next.get_or_insert(end);
        if p.ended {
            return Ok(());
        }
        if fresh.elapsed() > STALE {
            return Err(bad("no new segments"));
        }
        sleep(Duration::from_secs((p.target / 2).clamp(1, 5)));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn packet(pid: u16, start: bool, stuffing: usize, payload: &[u8]) -> Vec<u8> {
        let mut p = vec![0x47, (pid >> 8) as u8 | if start { 0x40 } else { 0 }, pid as u8, 0x10];
        let mut body = if start { vec![0, 0, 1, 0xc0, 0, 0, 0x80, 0, 5, 9, 9, 9, 9, 9] } else { vec![] };
        body.extend_from_slice(payload);
        if stuffing > 0 {
            p[3] = 0x30;
            p.push(stuffing as u8 - 1);
            p.resize(4 + stuffing, 0xff);
        }
        p.extend(body);
        assert_eq!(p.len(), PACKET);
        p
    }

    #[test]
    fn demux_keeps_only_audio_for_any_read_size() {
        let mut ts = packet(0, true, 0, &[7; 170]); // starts like audio but is found on pid 0 below
        ts[7] = 0; // tables have no audio header
        ts.extend(packet(256, true, 0, &[1; 170]));
        ts.extend(packet(257, false, 0, &[9; 184]));
        ts.extend(packet(256, false, 0, &[2; 184]));
        ts.extend(packet(256, false, 84, &[3; 100]));
        let mut want = vec![1u8; 170];
        want.extend([2; 184]);
        want.extend([3; 100]);
        for size in [1, 7, 187, 188, 189, 5000] {
            let (mut d, mut got) = (Demux::default(), Vec::new());
            for part in ts.chunks(size) {
                d.feed(part, &mut |b| got.extend_from_slice(b));
            }
            assert_eq!(got, want, "read size {size}");
        }
    }

    #[test]
    fn demux_survives_garbage() {
        let mut x = 1u32;
        let noise: Vec<u8> = (0..200_000)
            .map(|i| {
                x = x.wrapping_mul(1664525).wrapping_add(1013904223);
                if i % 188 == 0 { 0x47 } else { (x >> 24) as u8 }
            })
            .collect();
        let mut d = Demux::default();
        let mut n = 0;
        d.feed(&noise, &mut |b| n += b.len());
        assert!(n <= noise.len());
    }

    #[test]
    fn plain_aac_is_passed_on() {
        let (mut d, mut got) = (Demux::default(), Vec::new());
        d.feed(&[0xff, 0xf1, 0x47], &mut |b| got.extend_from_slice(b));
        d.feed(&[0x47, 1], &mut |b| got.extend_from_slice(b));
        assert_eq!(got, [0xff, 0xf1, 0x47, 0x47, 1]);
    }

    #[test]
    fn playlists() {
        let p = parse("#EXTM3U\r\n#EXT-X-MEDIA-SEQUENCE: 7\r\n#EXT-X-TARGETDURATION:4\r\n#EXTINF:4,\r\na.ts\r\nb.ts\r\n").unwrap();
        assert_eq!((p.first, p.target, p.parts.len(), p.ended), (7, 4, 2, false));
        let m = parse("#EXTM3U\n#EXT-X-STREAM-INF:PROGRAM-ID=1,BANDWIDTH=9\nhi\n#EXT-X-STREAM-INF:BANDWIDTH=3\nlo\n").unwrap();
        assert_eq!(m.variants.iter().min_by_key(|v| v.0).unwrap().1, "lo");
        assert!(parse("<html>").is_err());
        assert!(parse("#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI=\"k\"\n").is_err());
    }
}
