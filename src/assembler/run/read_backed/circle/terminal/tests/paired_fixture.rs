use super::{rc, Reads};
use std::fs;

pub(super) fn paired_library(seq: &[u8], extension: &[u8]) -> Reads {
    let prefix =
        std::env::temp_dir().join(format!("ivanka-terminal-paired-{}", std::process::id()));
    let (a, b) = (
        prefix.with_extension("r1.fq"),
        prefix.with_extension("r2.fq"),
    );
    let (mut first, mut second) = (String::new(), String::new());
    for i in 0..9 {
        let start = seq.len() - 80 - 8 * i;
        let mut genomic = [seq[start..].to_vec(), extension.to_vec()].concat();
        if i == 8 {
            let at = genomic.len() - extension.len();
            genomic[at] = if genomic[at] == b'A' { b'C' } else { b'A' };
        }
        for (text, s) in [
            (&mut first, seq[start - 96..start].to_vec()),
            (&mut second, rc(&genomic)),
        ] {
            let quality = "I".repeat(s.len());
            text.push_str(&format!(
                "@p{i}\n{}\n+\n{quality}\n",
                String::from_utf8(s).unwrap()
            ));
        }
    }
    fs::write(&a, first).unwrap();
    fs::write(&b, second).unwrap();
    let reads = Reads::load(a.to_str().unwrap(), b.to_str().unwrap(), None).unwrap();
    fs::remove_file(a).unwrap();
    fs::remove_file(b).unwrap();
    reads
}
