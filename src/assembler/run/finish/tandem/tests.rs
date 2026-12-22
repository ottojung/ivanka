use super::{detect, split};

fn genome(seed: u64, len: usize, rate: u64, from: Option<&[u8]>) -> Vec<u8> {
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

#[test]
fn a_split_piece_that_repeats_another_contig_is_dropped() {
    let path = std::env::temp_dir().join(format!("ivanka-tandem-{}.fa", std::process::id()));
    let plain = genome(13, 9000, 1, None);
    let mut chimera = genome(17, 9000, 50, Some(&plain));
    chimera.extend_from_slice(&plain);
    let text = format!(">c0\n{}\n>c1\n{}\n", ascii(&plain), ascii(&chimera));
    std::fs::write(&path, text).unwrap();
    assert_eq!(split(path.to_str().unwrap(), 2, 2).unwrap(), 2);
    let out = std::fs::read_to_string(&path).unwrap();
    let headers: Vec<&str> = out.lines().filter(|l| l.starts_with('>')).collect();
    assert_eq!(headers[0], ">c0 len=9000");
    assert!(headers[1].starts_with(">c1 len=") && headers.len() == 2);
    std::fs::remove_file(&path).unwrap();
}

fn ascii(seq: &[u8]) -> &str {
    std::str::from_utf8(seq).unwrap()
}
