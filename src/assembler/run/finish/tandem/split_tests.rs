use super::tests::{ascii, genome};
use super::*;

#[test]
fn a_split_piece_that_repeats_another_contig_is_dropped() {
    let path = std::env::temp_dir().join(format!("ivanka-tandem-{}.fa", std::process::id()));
    let plain = genome(13, 9000, 1, None);
    let mut chimera = genome(17, 9000, 50, Some(&plain));
    chimera.extend_from_slice(&plain);
    let text = format!(">c0\n{}\n>c1\n{}\n", ascii(&plain), ascii(&chimera));
    std::fs::write(&path, text).unwrap();
    let reads = Reads {
        seqs: Vec::new(),
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 0,
        overhang_cache: Default::default(),
        overlength_rejections: Default::default(),
    };
    assert_eq!(split(path.to_str().unwrap(), 2, &reads, 16).unwrap(), 2);
    let out = std::fs::read_to_string(&path).unwrap();
    let headers: Vec<&str> = out.lines().filter(|l| l.starts_with('>')).collect();
    assert_eq!(headers[0], ">c0 len=9000");
    assert!(headers[1].starts_with(">c1 len=") && headers.len() == 2);
    std::fs::remove_file(&path).unwrap();
}
