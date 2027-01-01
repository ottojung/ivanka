use super::{detect, split};

pub(super) fn genome(seed: u64, len: usize, rate: u64, from: Option<&[u8]>) -> Vec<u8> {
    let mut state = seed | 1;
    let mut next = || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        state
    };
    (0..len)
        .map(|i| match from {
            Some(f) if !next().is_multiple_of(rate) => f[i],
            _ => b"ACGT"[(next() & 3) as usize],
        })
        .collect()
}

#[test]
fn two_homologous_copies_in_tandem_are_found_and_divided() {
    let first = genome(7, 9000, 1, None);
    let mut seq = first.clone();
    seq.extend(genome(11, 9000, 50, Some(&first)));
    let t = detect::find(&seq).expect("a tandem");
    assert!(t.first_end.abs_diff(9000) < 200 && t.second_start.abs_diff(9000) < 200);
}

#[test]
fn one_genome_or_short_terminal_repeats_are_left_whole() {
    assert!(detect::find(&genome(3, 9000, 1, None)).is_none());
    let mut seq = genome(5, 9000, 1, None);
    let terminal = seq[..600].to_vec();
    seq[8400..].copy_from_slice(&terminal);
    assert!(detect::find(&seq).is_none());
}

pub(super) fn ascii(seq: &[u8]) -> &str {
    std::str::from_utf8(seq).unwrap()
}

#[test]
fn copies_at_offsets_in_neighbouring_100_letter_bands_count_together() {
    // 250 letters copied 2,400 letters on and 250 more 2,590 on: about 236
    // words each, under the 300-hit floor alone but over it together.
    let p = genome(13, 2000, 1, None);
    let filler = |seed, len| genome(seed, len, 1, None);
    let seq = [
        &p[..],
        &filler(17, 400),
        &p[..250],
        &filler(19, 1440),
        &p[1500..1750],
        &filler(23, 200),
    ]
    .concat();
    assert!(detect::find(&seq).is_some());
}
