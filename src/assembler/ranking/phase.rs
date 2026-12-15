use super::{canonical_kmer, HashMap, HashSet, K};

/// A near-end Hamming-1 alternative has no 61-base audit context, so the
/// audit cannot separate a real allele from an extension artefact. Original
/// sampled reads still carry exact 31-mers spanning the variant; count the
/// distinct alternate ones the retained parent lacks. Three witnesses match
/// the audit's own floor and keep the alternative in the ordinary FASTA.
pub(super) fn read_supported(
    seq: &[u8],
    retained: &[Vec<u8>],
    sampled: &HashMap<u64, u32>,
) -> bool {
    let Some(parent) = retained
        .iter()
        .find(|p| p.len() == seq.len() && p.iter().zip(seq).filter(|(a, b)| a != b).count() == 1)
    else {
        return true;
    };
    let pos = parent
        .iter()
        .zip(seq)
        .position(|(a, b)| a != b)
        .unwrap_or(0);
    let original: HashSet<u64> = parent.windows(K).filter_map(canonical_kmer).collect();
    let first = pos.saturating_sub(K - 1);
    let last = (pos + 1).min(seq.len().saturating_sub(K - 1));
    let witnesses = (first..last)
        .filter_map(|i| seq.get(i..i + K))
        .filter_map(canonical_kmer)
        .filter(|k| !original.contains(k) && sampled.get(k).copied().unwrap_or(0) >= 5)
        .collect::<HashSet<_>>()
        .len();
    if witnesses < 3 {
        eprintln!("IVANKA_UNPHASED_UNAUDITABLE len={} pos={pos}", seq.len());
    }
    witnesses >= 3
}
