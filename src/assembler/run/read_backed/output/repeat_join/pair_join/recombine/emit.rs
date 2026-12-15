use super::{canonical, Entry};

/// Append both prefix/suffix recombinants at every boundary.
///
/// The family grows the cap by its own size, like the late-fork family: it is
/// additive evidence and must not displace an entry the ordinary pipeline
/// already selected. Duplicates modulo orientation are skipped.
pub(super) fn variants(
    entries: &mut Vec<Entry>,
    secondary: &[u8],
    primary: &[u8],
    offset: isize,
    boundaries: &[usize],
    cap: usize,
) {
    let cap = cap.saturating_add(2 * boundaries.len());
    let mut seen: Vec<Vec<u8>> = entries.iter().map(|(_, s)| canonical(s)).collect();
    for &at in boundaries {
        let other = ((at as isize - offset).max(0) as usize).min(primary.len());
        let forward = [&secondary[..at], &primary[other..]].concat();
        push(entries, &mut seen, forward, at, cap);
        let reverse = [&primary[..other], &secondary[at..]].concat();
        push(entries, &mut seen, reverse, at, cap);
    }
}

fn push(
    entries: &mut Vec<Entry>,
    seen: &mut Vec<Vec<u8>>,
    sequence: Vec<u8>,
    at: usize,
    cap: usize,
) {
    if entries.len() >= cap {
        return;
    }
    let key = canonical(&sequence);
    if seen.contains(&key) {
        return;
    }
    seen.push(key);
    eprintln!("IVANKA_RECOMBINE {} {}", at, sequence.len());
    entries.push((
        format!(">ivanka_recombine_{} len={}", at, sequence.len()),
        sequence,
    ));
}
