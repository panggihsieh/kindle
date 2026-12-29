//! The few things that need Linux itself: memory figures and process safety.
use std::process::Command;

#[cfg(target_os = "linux")]
pub fn die_with_parent(cmd: &mut Command) {
    use std::os::unix::process::CommandExt;
    extern "C" {
        fn prctl(option: i32, arg: std::ffi::c_ulong, ...) -> i32;
    }
    const PR_SET_PDEATHSIG: i32 = 1;
    const SIGKILL: std::ffi::c_ulong = 9;
    // radio.sh stops us with kill -9, so we cannot clean up: let the kernel do it.
    unsafe {
        cmd.pre_exec(|| {
            prctl(PR_SET_PDEATHSIG, SIGKILL);
            Ok(())
        });
    }
}

#[cfg(not(target_os = "linux"))]
pub fn die_with_parent(_: &mut Command) {}

/// If memory ever runs out, the kernel should end the radio and not the clock page.
/// The page also goes first when both want the processor. The decoder inherits this.
pub fn yield_to_the_page() {
    #[cfg(target_os = "linux")]
    {
        extern "C" {
            fn nice(step: i32) -> i32;
        }
        unsafe { nice(5) };
    }
    if std::fs::write("/proc/self/oom_adj", "12").is_err() {
        let _ = std::fs::write("/proc/self/oom_score_adj", "800");
    }
}

fn field(text: &str, name: &str) -> Option<u64> {
    text.lines().find_map(|l| l.strip_prefix(name)?.strip_prefix(':')?.split_whitespace().next()?.parse().ok())
}

/// Memory that programs can still get, in KB. Old kernels have no MemAvailable, and
/// their "Cached" also counts /tmp and running programs, which cannot be given back.
/// Counting those would hide a shortage until the whole system stalls.
pub fn available(meminfo: &str) -> Option<u64> {
    field(meminfo, "MemAvailable").or_else(|| {
        let files = match (field(meminfo, "Active(file)"), field(meminfo, "Inactive(file)")) {
            (Some(a), Some(i)) => a + i,
            _ => field(meminfo, "Buffers").unwrap_or(0) + field(meminfo, "Cached").unwrap_or(0),
        };
        Some(field(meminfo, "MemFree")? + files.saturating_sub(field(meminfo, "Mapped").unwrap_or(0)))
    })
}

/// Memory a process really uses, in KB.
pub fn used_by(pid: &str) -> u64 {
    std::fs::read_to_string(format!("/proc/{pid}/status")).ok().and_then(|s| field(&s, "VmRSS")).unwrap_or(0)
}

#[cfg(test)]
mod tests {
    #[test]
    fn meminfo() {
        let old = "MemTotal:  255000 kB\nMemFree:   3000 kB\nBuffers:  500 kB\nCached:  40000 kB\nSwapCached: 9 kB\n";
        assert_eq!(super::available(old), Some(43_500));
        let k5 = "MemFree: 3000 kB\nCached: 40000 kB\nActive(file): 12000 kB\nInactive(file): 14000 kB\nMapped: 20000 kB\n";
        assert_eq!(super::available(k5), Some(9_000));
        assert_eq!(super::available("MemFree: 1 kB\nMemAvailable: 77 kB\n"), Some(77));
        assert_eq!(super::available(""), None);
    }
}
