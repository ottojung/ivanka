use std::collections::HashSet;

/// How repeated observations are counted as independent support. `None`
/// counts every pair record; `Pair` collapses exact duplicate pairs;
/// `Anchor` keeps one witness per distinct mate locus at each step.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(crate) enum Dedup {
    #[default]
    None,
    Pair,
    Anchor,
}

/// Collapse exact duplicate read pairs, keeping the first occurrence.
pub(crate) fn dedup_pairs(pairs: &[(Vec<u8>, Vec<u8>)]) -> Vec<(Vec<u8>, Vec<u8>)> {
    let mut seen = HashSet::new();
    pairs
        .iter()
        .filter(|pair| seen.insert((*pair).clone()))
        .cloned()
        .collect()
}

pub(crate) fn rc(seq: &[u8]) -> Vec<u8> {
    seq.iter()
        .rev()
        .map(|&b| match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            other => other,
        })
        .collect()
}

pub(crate) fn index(base: u8) -> Option<usize> {
    match base {
        b'A' => Some(0),
        b'C' => Some(1),
        b'G' => Some(2),
        b'T' => Some(3),
        _ => None,
    }
}

pub(crate) fn find(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    if needle.is_empty() || needle.len() > haystack.len() {
        return None;
    }
    haystack.windows(needle.len()).position(|w| w == needle)
}
