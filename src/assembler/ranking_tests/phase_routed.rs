use super::*;

fn alt(seed: u64, len: usize, positions: &[usize]) -> Pair {
    let major = path(seed, len);
    let mut minor = major.clone();
    for &pos in positions {
        minor[pos] = if major[pos] == b'A' { b'C' } else { b'A' };
    }
    let sampled = sampled(&minor);
    (vec![major, minor], vec![300, 150], sampled)
}

fn run(pair: Pair, protected: usize) -> (usize, usize) {
    let (seqs, support, sampled) = pair;
    let (kept, variants) =
        select_supported_contigs_with_kmers(seqs, support, 16, protected, &sampled, None);
    (kept.len(), variants.len())
}

#[test]
fn near_end_alternative_with_read_support_is_kept() {
    assert_eq!(run(alt(871, 1000, &[5]), 0), (2, 0));
}

#[test]
fn near_end_alternative_without_read_support_is_withheld() {
    let (seqs, support, _) = alt(871, 1000, &[5]);
    let sampled = sampled(&seqs[0]);
    assert_eq!(run((seqs, support, sampled), 0), (1, 0));
}

#[test]
fn seed_is_kept_regardless_of_read_support() {
    let (seqs, support, _) = alt(871, 1000, &[5]);
    let sampled = sampled(&seqs[0]);
    assert_eq!(run((seqs, support, sampled), 2), (2, 0));
}

#[test]
fn central_alternative_still_routes_to_audit() {
    assert_eq!(run(alt(871, 1000, &[500]), 0), (1, 1));
}

#[test]
fn two_snv_haplotype_is_not_routed() {
    assert_eq!(run(alt(871, 2000, &[5, 500]), 0), (1, 0));
}

#[test]
fn production_empty_map_stays_inert() {
    let (seqs, support, _) = alt(871, 1000, &[5]);
    assert_eq!(run((seqs, support, Default::default()), 0), (1, 0));
}
