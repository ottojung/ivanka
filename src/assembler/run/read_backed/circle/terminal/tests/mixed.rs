use super::fixture::path;
use super::{evidence, rc, recover_entries, robust, Reads};
use std::fs;

// Six uniquely placed mates support the true 16-base extension; one
// conflicting read has a mate duplicated in the path, so only original
// pair geometry can reject it.
fn library(sequence: &[u8], extension: &[u8]) -> Reads {
    let prefix = std::env::temp_dir().join(format!("ivanka-terminal-mixed-{}", std::process::id()));
    let a = prefix.with_extension("r1.fq");
    let b = prefix.with_extension("r2.fq");
    let (mut first, mut second) = (String::new(), String::new());
    let starts = [100, 180, 500, 580, 660, 740];
    for i in 0..7 {
        let (chunk, mate) = if i < 6 {
            (
                extension.to_vec(),
                sequence[starts[i]..starts[i] + 80].to_vec(),
            )
        } else {
            (path(919, 16), sequence[300..380].to_vec())
        };
        let read = rc(&[sequence[sequence.len() - 80..].to_vec(), chunk].concat());
        for (text, s) in [(&mut first, mate), (&mut second, read)] {
            text.push_str(&format!(
                "@p{i}\n{}\n+\n{}\n",
                String::from_utf8(s.clone()).unwrap(),
                "I".repeat(s.len())
            ));
        }
    }
    fs::write(&a, first).unwrap();
    fs::write(&b, second).unwrap();
    let reads = Reads::load(a.to_str().unwrap(), b.to_str().unwrap(), None).unwrap();
    for f in [a, b] {
        fs::remove_file(f).unwrap();
    }
    reads
}

#[test]
fn paired_geometry_completes_a_reopened_terminal_repeat() {
    let mut sequence = path(713, 900);
    let copied = sequence[300..380].to_vec();
    sequence[400..480].copy_from_slice(&copied);
    let tail = path(918, 16);
    let reads = library(&sequence, &tail);
    assert!(evidence::next(&sequence, &reads).is_none());
    assert!(robust::next(&sequence, &reads).is_none());
    let paired = robust::paired_next(&sequence, &reads).unwrap();
    assert_eq!(paired.as_slice(), tail);
    let entries = vec![("header".into(), sequence.clone())];
    let recovered = recover_entries(entries, true, &sequence, &reads, sequence.len() + 16);
    assert_eq!(recovered[0].1, [sequence, tail.to_vec()].concat());
}
