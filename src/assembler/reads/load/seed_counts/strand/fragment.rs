#[cfg(feature = "fragment-signature-experiment")]
use super::support::Coordinates;
use super::support::COPY_CAP;

/// Insert used by the placement walk. The signature experiment does not use
/// fragment geometry, so every pair is accepted with a sentinel insert; other
/// experiments drop pairs whose mates do not overlap enough to decide.
pub(super) fn insert(first: &[u8], second: &[u8]) -> Option<usize> {
    if cfg!(feature = "fragment-signature-experiment") {
        Some(0)
    } else {
        super::insert::insert(first, second)
    }
}

/// Order-independent fingerprint of a fragment's two 5' ends. A strand flip
/// only swaps the mates, and every amplification copy starts from the same
/// original fragment, so copies collide while independent fragments do not.
#[cfg(feature = "fragment-signature-experiment")]
fn signature(first: &[u8], second: &[u8]) -> u32 {
    let pack = |read: &[u8]| {
        read.iter().take(16).fold(0u32, |word, &base| {
            (word << 2)
                | match base {
                    b'A' => 0,
                    b'C' => 1,
                    b'G' => 2,
                    _ => 3,
                }
        })
    };
    let (a, b) = (pack(first), pack(second));
    let (low, high) = if a <= b { (a, b) } else { (b, a) };
    low.rotate_left(16) ^ high.wrapping_mul(0x9E37_79B1)
}

/// Admissibility from signature multiplicity alone. A seed is kept only when
/// two distinct fragment signatures, each at most the shared cap, support it.
/// One amplified fragment therefore cannot vouch, and two molecules that share
/// a fragment coordinate are indistinguishable without a UMI and stay merged.
#[cfg(feature = "fragment-signature-experiment")]
pub(super) fn admissible(coordinates: &Coordinates, key: u64) -> bool {
    let Some(entries) = coordinates.support.get(&key) else {
        return false;
    };
    let count = |molecule: u32| coordinates.copies.get(&(molecule, 0)).copied().unwrap_or(0);
    entries.iter().enumerate().any(|(i, &(molecule, _))| {
        count(molecule) <= COPY_CAP
            && entries[i + 1..]
                .iter()
                .any(|&(other, _)| molecule != other && count(other) <= COPY_CAP)
    })
}
/// Original-molecule id as seen by the seed gate. Without UMI tags the
/// signature experiment identifies an original fragment by the canonical pair
/// of mate 5' k-mers, which amplification copies share and independent
/// fragments almost never share; other experiments keep the loaded UMI id.
pub(super) fn molecule(molecules: &[u32], pair: usize, first: &[u8], second: &[u8]) -> u32 {
    if cfg!(feature = "fragment-signature-experiment") {
        signature(first, second)
    } else {
        molecules[pair]
    }
}
