use super::{genome, split};
#[test]
fn a_split_piece_that_repeats_another_contig_is_dropped() {
    let path = std::env::temp_dir().join(format!("ivanka-tandem-{}.fa", std::process::id()));
    let plain = genome(13, 9000, 1, None);
    let mut chimera = genome(17, 9000, 50, Some(&plain));
    chimera.extend_from_slice(&plain);
    let text = format!(">c0\n{}\n>c1\n{}\n", ascii(&plain), ascii(&chimera));
    std::fs::write(&path, text).unwrap();
    assert_eq!(split(path.to_str().unwrap(), 2).unwrap(), 2);
    let out = std::fs::read_to_string(&path).unwrap();
    let headers: Vec<&str> = out.lines().filter(|l| l.starts_with('>')).collect();
    assert_eq!(headers[0], ">c0 len=9000");
    assert!(headers[1].starts_with(">c1 len=") && headers.len() == 2);
    std::fs::remove_file(&path).unwrap();
}

fn ascii(seq: &[u8]) -> &str {
    std::str::from_utf8(seq).unwrap()
}

#[test]
fn a_short_surviving_second_copy_keeps_the_whole_contig() {
    let path = std::env::temp_dir().join(format!("ivanka-tandem-short-{}.fa", std::process::id()));
    let first = genome(19, 9000, 1, None);
    let mut seq = first.clone();
    seq.extend(genome(23, 2500, 30, Some(&first[6500..])));
    std::fs::write(&path, format!(">c0\n{}\n", ascii(&seq))).unwrap();
    assert_eq!(split(path.to_str().unwrap(), 1).unwrap(), 1);
    let out = std::fs::read_to_string(&path).unwrap();
    assert!(out.starts_with(">c0 len=") && !out.contains("_tandem"));
    std::fs::remove_file(&path).unwrap();
}
