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

/// Mixed-depth library: every 60 nt window of both haplotypes, the second at
/// lower copy number, as original pairs with matching mate identities.
pub(super) fn mixed_reads(h0: &[u8], h1: &[u8]) -> Reads {
    let (mut fwd, mut rev) = (Vec::new(), Vec::new());
    for start in (0..h0.len() - 60).step_by(5) {
        for (haplotype, copies) in [(h0, 10), (h1, 4)] {
            let window = haplotype[start..start + 60].to_vec();
            for _ in 0..copies {
                fwd.push(window.clone());
                rev.push(rc(&window));
            }
        }
    }
    let dir = std::env::temp_dir().join(format!(
        "ivanka-fork-{}-{:?}",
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

#[cfg(feature = "phase-lock-primary-experiment")]
#[test]
fn phase_lock_keeps_the_first_fork_mask() {
    let (mut blocked, first) = (None, [7].into());
    super::path::lock(&mut blocked, Some(&first));
    super::path::lock(&mut blocked, Some(&[9].into()));
    assert_eq!(blocked, Some([7].into()));
}
