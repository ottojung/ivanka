use super::seed_counts as counts;
#[cfg(all(test, feature = "umi-seed-experiment"))]
use super::seed_counts::collect;
use std::collections::HashMap;

/// The single nonempty UB:Z token value in a header, if exactly one is present.
#[cfg(feature = "umi-seed-experiment")]
fn token(h: &str) -> Option<&str> {
    let mut tokens = h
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
pub(super) fn note(umis: &mut Vec<String>, valid: &mut bool, _a: &str, _b: &str) {
    #[cfg(feature = "umi-seed-experiment")]
    let pair = (token(_a), token(_b));
    #[cfg(not(feature = "umi-seed-experiment"))]
    let pair = (None::<&str>, None::<&str>);
    match pair {
        (Some(x), Some(y)) if x == y => umis.push(x.to_owned()),
        _ => {
            *valid = false;
            umis.push(String::new());
        }
    }
}

/// Keep the per-pair tokens only when every pair carried a valid token.
pub(super) fn finish(umis: Vec<String>, valid: bool) -> Vec<String> {
    if valid {
        umis
    } else {
        Vec::new()
    }
}

/// Seed support for a freshly loaded pair set. Molecule-weighted support
/// applies only under the experiment feature with a valid token per pair;
/// otherwise this is exactly the ordinary read-count collection.
pub(super) fn seed_counts(seqs: &[Vec<u8>], audit: bool, umis: &[String]) -> HashMap<u64, u32> {
    #[cfg(feature = "umi-seed-experiment")]
    if !umis.is_empty() && umis.len() == seqs.len() / 4 {
        return counts::molcount::collect(seqs, umis, audit);
    }
    #[cfg(not(feature = "umi-seed-experiment"))]
    let _ = umis;
    counts::collect(seqs, audit)
}

#[cfg(all(test, feature = "umi-seed-experiment"))]
mod tests;
