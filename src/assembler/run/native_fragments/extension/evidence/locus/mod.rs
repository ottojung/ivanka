use super::rc;

/// Minimum exact match used to anchor a mate, and the maximum contig
/// distance upstream of the right end retained by the sealed MAS
/// prototype.
const MIN_MATCH: usize = 25;
const MAX_INSERT: usize = 1000;

/// Exactly one maximal match of the mate (either orientation) in the
/// contig, with its start inside the insert-size window of the right end.
pub(super) fn unique(contig: &[u8], mate: &[u8]) -> Option<usize> {
    let reverse = rc(mate);
    let mut loci = Vec::new();
    for oriented in [mate.to_vec(), reverse] {
        for (pos, len) in maximal(contig, &oriented) {
            if contig
                .len()
                .checked_sub(pos)
                .is_some_and(|d| d <= MAX_INSERT)
            {
                loci.push((pos, len));
            }
        }
    }
    loci.sort_unstable();
    loci.dedup();
    (loci.len() == 1).then(|| loci[0].0)
}

/// Maximal exact matches of `pat` starting at `pat[0]`.
fn maximal(contig: &[u8], pat: &[u8]) -> Vec<(usize, usize)> {
    let mut out = Vec::new();
    if pat.len() < MIN_MATCH || contig.len() < MIN_MATCH {
        return out;
    }
    let mut start = 0;
    while let Some(found) = find(&contig[start..], &pat[..MIN_MATCH]) {
        let pos = start + found;
        let mut len = MIN_MATCH;
        while pos + len < contig.len() && len < pat.len() && contig[pos + len] == pat[len] {
            len += 1;
        }
        out.push((pos, len));
        start = pos + 1;
    }
    out
}

fn find(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.is_empty() || needle.len() > haystack.len() {
        return None;
    }
    haystack.windows(needle.len()).position(|w| w == needle)
}

#[cfg(test)]
mod tests;
