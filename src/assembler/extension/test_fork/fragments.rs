use super::{rc, Reads};

fn fastq(dir: &std::path::Path, name: &str, reads: &[Vec<u8>]) -> String {
    let path = dir.join(name);
    let mut text = String::new();
    for (i, read) in reads.iter().enumerate() {
        text.push_str(&format!(
            "@r{i}\n{}\n+\n{}\n",
            String::from_utf8(read.clone()).unwrap(),
            "!".repeat(read.len())
        ));
    }
    std::fs::write(&path, text).unwrap();
    path.to_str().unwrap().to_string()
}

/// Paired fragments of one insert length, `copies` per haplotype, every
/// `stride` starts: each mate is an end of the same original molecule.
pub(super) fn fragments(
    h0: &[u8],
    h1: &[u8],
    copies: (usize, usize),
    insert: usize,
    read: usize,
    stride: usize,
) -> Reads {
    let (mut fwd, mut rev) = (Vec::new(), Vec::new());
    for start in (0..h0.len().saturating_sub(insert)).step_by(stride) {
        for (haplotype, copies) in [(h0, copies.0), (h1, copies.1)] {
            for _ in 0..copies {
                fwd.push(haplotype[start..start + read].to_vec());
                rev.push(rc(&haplotype[start + insert - read..start + insert]));
            }
        }
    }
    let dir = std::env::temp_dir().join(format!(
        "ivanka-mate-{}-{:?}",
        std::process::id(),
        std::thread::current().id()
    ));
    std::fs::create_dir_all(&dir).unwrap();
    let reads = Reads::load(
        &fastq(&dir, "R1.fastq", &fwd),
        &fastq(&dir, "R2.fastq", &rev),
        None,
    )
    .unwrap();
    std::fs::remove_dir_all(&dir).unwrap();
    reads
}
