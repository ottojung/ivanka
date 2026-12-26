use super::{replaced, select_supported_contigs, MIN_NEW};

fn dna(mut x: u64, len: usize) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

/// A full path ranked below its own end-clipped copy replaces that copy:
/// the output keeps one contig and gains the clipped end.
#[test]
fn redundant_path_with_new_end_replaces_its_clipped_copy() {
    let genome = dna(17, 8000);
    let clipped = genome[200..].to_vec();
    let seqs = vec![clipped.clone(), genome.clone()];
    let out = select_supported_contigs(seqs, vec![clipped.len(), genome.len() / 2], 4, 0);
    assert_eq!(out, vec![genome]);
}

/// Without the replacement the full path is plain redundant (>= 95% shared).
#[test]
fn clipped_end_alone_would_be_withheld() {
    let genome = dna(17, 8000);
    let retained = vec![genome[200..].to_vec()];
    assert_eq!(replaced(&genome, &retained, &[false]), Some(0));
    assert_eq!(replaced(&genome, &retained, &[true]), None, "seeds stay");
    let short = genome[200 - MIN_NEW + 10..].to_vec();
    assert_eq!(
        replaced(&short, &retained, &[false]),
        None,
        "too little new"
    );
}

/// New 31-mers inside the candidate, or spread through it, never qualify,
/// nor does a candidate missing part of the retained contig.
#[test]
fn internal_scattered_or_partial_novelty_does_not_replace() {
    let genome = dna(29, 8000);
    let retained = vec![genome.clone()];
    let inner = [&genome[..4000], &dna(5, 150), &genome[3970..]].concat();
    assert_eq!(replaced(&inner, &retained, &[false]), None);
    let mut spread = [&dna(7, 150)[..], &genome].concat();
    for i in (300..7900).step_by(97) {
        spread[i] = if spread[i] == b'A' { b'C' } else { b'A' };
    }
    assert_eq!(replaced(&spread, &retained, &[false]), None);
    let partial = [&dna(7, 150)[..], &genome[..7000]].concat();
    assert_eq!(replaced(&partial, &retained, &[false]), None);
}
