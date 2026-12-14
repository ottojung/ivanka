use super::seed_counts as counts;
use std::collections::HashMap;

#[cfg(feature = "umi-pair-identity-experiment")]
mod cluster;
mod identity;
pub(super) use identity::finish;

/// The single nonempty UB:Z token value in a header, if exactly one is present.
fn token(header: &str) -> Option<&str> {
    let mut tokens = header
        .split_ascii_whitespace()
        .filter(|t| t.starts_with("UB:Z:"));
    let value = tokens.next()?.strip_prefix("UB:Z:")?;
    if value.is_empty() || tokens.next().is_some() {
        return None;
    }
    Some(value)
}

/// Record one pair's molecule token. Any pair without exactly one agreeing
/// UB:Z token on both mates invalidates UMI evidence for the whole input,
/// so partially tagged libraries fall back to read-count evidence.
pub(super) fn note(umis: &mut Vec<String>, valid: &mut bool, first: &str, second: &str) {
    match (token(first), token(second)) {
        (Some(a), Some(b)) if a == b => umis.push(a.to_owned()),
        _ => {
            *valid = false;
            umis.push(String::new());
        }
    }
}

/// Seed support for a freshly loaded pair set. Molecule-weighted support
/// applies only under the experiment feature with a valid token per pair;
/// otherwise this is exactly the ordinary read-count collection.
pub(super) fn seed_counts(seqs: &[Vec<u8>], audit: bool, molecules: &[u32]) -> HashMap<u64, u32> {
    #[cfg(feature = "umi-molecule-experiment")]
    if !molecules.is_empty() && molecules.len() == seqs.len() / 4 {
        return counts::molcount::collect(seqs, molecules, audit);
    }
    let _ = molecules;
    counts::collect(seqs, audit)
}

#[cfg(test)]
mod tests;
