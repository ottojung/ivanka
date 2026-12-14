use super::{canonical_kmer, HashSet, K};

// A suppressed candidate one substitution away from a retained contig is the
// class the audit guard exists for. Measure exact original-read witnesses for
// the alternate allele instead of assuming the class is empty. Diagnostic
// only: selection has already decided before this runs.
pub(super) fn suppressed(
    seq: &[u8],
    support: usize,
    retained: &[Vec<u8>],
    read_seqs: Option<&[Vec<u8>]>,
) {
    let (distance, position, prior) = nearest(seq, retained);
    let reads = read_seqs.unwrap_or(&[]);
    let witnesses = prior.map_or(0, |prior| alternate_witnesses(seq, prior, position, reads));
    let h1 = usize::from(distance == 1);
    eprintln!("IVANKA_SUPPRESSED_CLASS len={} support={support} min_distance={distance} hamming1={h1} position={position} alternate_read_witnesses={witnesses}", seq.len());
}

// Distance, first substitution offset and closest equal-length contig.
// Different lengths are not comparable haplotypes.
pub(crate) fn nearest<'a>(seq: &[u8], retained: &'a [Vec<u8>]) -> (usize, usize, Option<&'a [u8]>) {
    let mut best = (usize::MAX, 0, None);
    for prior in retained.iter().filter(|prior| prior.len() == seq.len()) {
        let distance = prior.iter().zip(seq).filter(|(a, b)| a != b).count();
        if distance < best.0 {
            let position = prior.iter().zip(seq).position(|(a, b)| a != b).unwrap_or(0);
            best = (
                distance,
                position,
                (distance == 1).then_some(prior.as_slice()),
            );
        }
    }
    best
}

// Reads carrying an alternate 31-mer spanning the substitution and absent
// from the parent witness an allele the retained set lacks.
pub(crate) fn alternate_witnesses(
    seq: &[u8],
    prior: &[u8],
    position: usize,
    reads: &[Vec<u8>],
) -> usize {
    let original: HashSet<u64> = prior.windows(K).filter_map(canonical_kmer).collect();
    let range = position.saturating_sub(K - 1)..(position + 1).min(seq.len().saturating_sub(K - 1));
    let alternate: HashSet<u64> = range
        .filter_map(|i| seq.get(i..i + K))
        .filter_map(canonical_kmer)
        .filter(|k| !original.contains(k))
        .collect();
    reads
        .iter()
        .filter(|read| {
            read.windows(K)
                .filter_map(canonical_kmer)
                .any(|k| alternate.contains(&k))
        })
        .count()
}
