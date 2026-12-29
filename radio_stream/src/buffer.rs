//! Audio waiting to be played. Its size limit can change while it runs.
//! A full buffer blocks the download, so the network slows down instead of memory growing.
use std::collections::VecDeque;
use std::sync::{Condvar, Mutex, MutexGuard};
use std::time::{Duration, Instant};

pub const CHUNK: usize = 16 * 1024;
const MAX_TITLES: usize = 20;

struct State {
    chunks: VecDeque<Vec<u8>>,
    len: usize,
    cap: usize,
    total: u64,
    ended: bool,
    /// Titles with the place in the stream where they start.
    titles: VecDeque<(u64, String)>,
}

pub struct Buffer {
    state: Mutex<State>,
    changed: Condvar,
}

impl Buffer {
    pub fn new(cap: usize) -> Self {
        Buffer {
            state: Mutex::new(State { chunks: VecDeque::new(), len: 0, cap, total: 0, ended: false, titles: VecDeque::new() }),
            changed: Condvar::new(),
        }
    }

    fn lock(&self) -> MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(|e| e.into_inner())
    }

    /// Adds data, waiting while the buffer is full. Never holds more than the limit.
    pub fn push(&self, mut data: &[u8]) {
        let mut s = self.lock();
        while !data.is_empty() {
            if s.len >= s.cap {
                s = self.changed.wait(s).unwrap_or_else(|e| e.into_inner());
                continue;
            }
            let free = s.cap - s.len;
            if s.chunks.back().map_or(true, |c| c.len() == CHUNK) {
                s.chunks.push_back(Vec::with_capacity(CHUNK));
            }
            let last = s.chunks.back_mut().unwrap();
            let n = data.len().min(free).min(CHUNK - last.len());
            last.extend_from_slice(&data[..n]);
            s.len += n;
            s.total += n as u64;
            data = &data[n..];
            self.changed.notify_all();
        }
    }

    /// Takes the next chunk; None once the stream has ended and everything was taken.
    pub fn pop(&self) -> Option<Vec<u8>> {
        let mut s = self.lock();
        loop {
            if let Some(chunk) = s.chunks.pop_front() {
                s.len -= chunk.len();
                self.changed.notify_all();
                return Some(chunk);
            }
            if s.ended {
                return None;
            }
            s = self.changed.wait(s).unwrap_or_else(|e| e.into_inner());
        }
    }

    /// Waits until `bytes` are ready (or the buffer is full or ended) or time runs out.
    pub fn wait_for(&self, bytes: usize, limit: Duration) {
        let end = Instant::now() + limit;
        let mut s = self.lock();
        while s.len < bytes.min(s.cap) && !s.ended {
            let left = end.saturating_duration_since(Instant::now());
            if left.is_zero() {
                return;
            }
            s = self.changed.wait_timeout(s, left).unwrap_or_else(|e| e.into_inner()).0;
        }
    }

    /// Remembers a title for the audio that is added next.
    pub fn title(&self, text: String) {
        let mut s = self.lock();
        let at = s.total;
        s.titles.push_back((at, text));
        if s.titles.len() > MAX_TITLES {
            s.titles.pop_front();
        }
    }

    /// The latest title whose audio has reached the decoder, once. The download can be
    /// half a minute ahead, so showing titles as they arrive would be too early.
    pub fn title_due(&self) -> Option<String> {
        let mut s = self.lock();
        let played = s.total - s.len as u64;
        let mut due = None;
        while s.titles.front().map_or(false, |t| t.0 < played) {
            due = s.titles.pop_front().map(|t| t.1);
        }
        due
    }

    pub fn set_cap(&self, cap: usize) {
        self.lock().cap = cap;
        self.changed.notify_all();
    }

    pub fn end(&self) {
        self.lock().ended = true;
        self.changed.notify_all();
    }

    /// Bytes waiting, current limit and bytes received since the start.
    pub fn stats(&self) -> (usize, usize, u64) {
        let s = self.lock();
        (s.len, s.cap, s.total)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Arc;
    use std::thread;

    #[test]
    fn keeps_order_and_never_exceeds_the_limit() {
        let b = Arc::new(Buffer::new(40_000));
        let writer = {
            let b = b.clone();
            thread::spawn(move || {
                let data: Vec<u8> = (0..1_000_000u32).map(|i| (i % 251) as u8).collect();
                for part in data.chunks(7_001) {
                    b.push(part);
                }
                b.end();
            })
        };
        let mut n = 0u32;
        while let Some(chunk) = b.pop() {
            assert!(b.stats().0 <= 40_000);
            for byte in chunk {
                assert_eq!(byte, (n % 251) as u8);
                n += 1;
            }
            if n > 500_000 {
                b.set_cap(20_000);
            }
        }
        assert_eq!(n, 1_000_000);
        writer.join().unwrap();
    }

    #[test]
    fn titles_wait_for_their_audio() {
        let b = Buffer::new(100_000);
        b.title("one".into());
        b.push(&[1; 20_000]);
        b.title("two".into());
        b.push(&[2; 30_000]);
        assert_eq!(b.title_due(), None);
        b.pop();
        assert_eq!(b.title_due().as_deref(), Some("one"));
        assert_eq!(b.title_due(), None);
        b.pop();
        assert_eq!(b.title_due().as_deref(), Some("two"));
        (0..1000).for_each(|n| b.title(n.to_string()));
        assert_eq!(b.lock().titles.len(), MAX_TITLES);
    }

    #[test]
    fn a_smaller_limit_blocks_until_drained() {
        let b = Arc::new(Buffer::new(64 * 1024));
        b.push(&[1; 60_000]);
        b.set_cap(10_000);
        let w = {
            let b = b.clone();
            thread::spawn(move || b.push(&[2; 100]))
        };
        thread::sleep(Duration::from_millis(50));
        assert_eq!(b.stats().0, 60_000);
        while b.stats().0 > 9_000 {
            b.pop();
        }
        w.join().unwrap();
        assert!(b.stats().0 <= 10_000);
    }
}
