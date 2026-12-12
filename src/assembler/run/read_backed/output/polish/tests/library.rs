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

/// Every 60 nt window of both haplotypes as original pairs; `copies` is the
/// number of independent fragments per window and haplotype.
pub(super) fn reads(h0: &[u8], h1: &[u8], copies: usize) -> Reads {
    let (mut fwd, mut rev) = (Vec::new(), Vec::new());
    for haplotype in [h0, h1] {
        if haplotype.len() <= 60 {
            continue;
        }
        for start in (0..haplotype.len() - 60).step_by(5) {
            let window = haplotype[start..start + 60].to_vec();
            for _ in 0..copies {
                fwd.push(window.clone());
                rev.push(rc(&window));
            }
        }
    }
    let dir = std::env::temp_dir().join(format!(
        "ivanka-polish-{}-{:?}",
        std::process::id(),
        std::thread::current().id()
    ));
    std::fs::create_dir_all(&dir).unwrap();
    let loaded = Reads::load(
        &fastq(&dir, "R1.fastq", &fwd),
        &fastq(&dir, "R2.fastq", &rev),
        None,
    )
    .unwrap();
    std::fs::remove_dir_all(&dir).unwrap();
    loaded
}
