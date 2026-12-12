use super::Entry;

fn revcomp(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|b| match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            other => *other,
        })
        .collect()
}

/// Drop a lower-priority entry only when an earlier entry already contains its
/// exact sequence (either strand). The kept union therefore preserves every
/// k-mer, seed and read-mapping target of the removed entry; an equal-length
/// Hamming-1 alternative or a contig with a unique k-mer is never removed.
pub(super) fn prune(entries: &[Entry]) -> Vec<Entry> {
    let mut kept: Vec<Entry> = Vec::new();
    for entry in entries {
        let seq = entry.1.as_slice();
        let rc = revcomp(seq);
        let contained = !seq.is_empty()
            && kept.iter().any(|(_, prior)| {
                prior.windows(seq.len()).any(|w| w == seq)
                    || prior.windows(rc.len()).any(|w| w == rc.as_slice())
            });
        if contained {
            eprintln!("IVANKA_FINAL_CONTAINED len={}", seq.len());
        } else {
            kept.push(entry.clone());
        }
    }
    kept
}

#[cfg(test)]
mod negative_tests;
#[cfg(test)]
mod tests;
