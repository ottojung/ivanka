use super::*;

// Equal-length pair differing only at position 0, with read sampling of the minor.
fn pair(seed: u64, len: usize, support: [usize; 2]) -> Pair {
    let major = path(seed, len);
    let mut minor = major.clone();
    minor[0] = if minor[0] == b'A' { b'C' } else { b'A' };
    let sampled = sampled(&minor);
    (vec![major, minor], support.to_vec(), sampled)
}

fn kept(seed: u64, len: usize, support: [usize; 2]) -> usize {
    let (seqs, counts, sampled) = pair(seed, len, support);
    select_supported_contigs_with_kmers(seqs, counts, 16, 0, &sampled, None)
        .0
        .len()
}

// The guard mirrors the audit's length floor exactly: 128 nt is eligible and
// 127 nt is not. Pin the inclusive boundary against an off-by-one.
#[test]
fn length_floor_boundary_is_exactly_128() {
    for (len, expected) in [(128, 2), (127, 1)] {
        assert_eq!(
            kept(0x0bad_c0de_0000_0030, len, [300, 150]),
            expected,
            "len={len}"
        );
    }
}

// The relative floor is inclusive at exactly four times the retained support.
#[test]
fn relative_support_boundary_is_inclusive_at_four_times() {
    for (minor, expected) in [(75, 2), (74, 1)] {
        assert_eq!(
            kept(0x0bad_c0de_0000_0031, 310, [300, minor]),
            expected,
            "minor={minor}"
        );
    }
}

// The absolute floor is inclusive at exactly 50 read records; retained support
// 200 makes the relative floor exactly satisfied too.
#[test]
fn absolute_support_boundary_is_inclusive_at_fifty() {
    for (minor, expected) in [(50, 2), (49, 1)] {
        assert_eq!(
            kept(0x0bad_c0de_0000_0032, 310, [200, minor]),
            expected,
            "minor={minor}"
        );
    }
}
