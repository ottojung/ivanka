use super::{rc, witness, Reads};
use std::fs;

fn random(seed: u64, len: usize) -> Vec<u8> {
    let mut n = seed;
    (0..len)
        .map(|_| {
            n ^= n << 13;
            n ^= n >> 7;
            n ^= n << 17;
            b"ACGT"[(n & 3) as usize]
        })
        .collect()
}

fn library(reads: &[Vec<u8>], tag: usize) -> Reads {
    let base = std::env::temp_dir().join(format!("ivanka-extension-{}-{tag}", std::process::id()));
    let (a, b) = (base.with_extension("r1.fq"), base.with_extension("r2.fq"));
    let mut text = [String::new(), String::new()];
    for (i, read) in reads.iter().enumerate() {
        let mate: Vec<u8> = (0..96).map(|j| b"ACGT"[(i + j) % 4]).collect();
        for (slot, s) in text.iter_mut().zip([read, &mate]) {
            slot.push_str(&format!(
                "@p{i}\n{}\n+\n{}\n",
                String::from_utf8(s.clone()).unwrap(),
                "I".repeat(s.len())
            ));
        }
    }
    fs::write(&a, &text[0]).unwrap();
    fs::write(&b, &text[1]).unwrap();
    let reads = Reads::load(a.to_str().unwrap(), b.to_str().unwrap(), None).unwrap();
    fs::remove_file(a).unwrap();
    fs::remove_file(b).unwrap();
    reads
}

#[test]
fn anchored_extension_decides_the_leading_copy() {
    let base = random(7, 3500);
    let (p, m) = (&base[..441], &base[441..2441]);
    let query = rc(&m[..100]);
    let genuine = library(&[[&p[361..], &m[..100]].concat()], 0);
    let fake = library(&[[&base[2741..2821], &m[..100]].concat()], 1);
    assert_eq!(witness::support(&query, &rc(p), &genuine), Some(true));
    assert_eq!(witness::support(&query, &rc(p), &fake), Some(false));
}
