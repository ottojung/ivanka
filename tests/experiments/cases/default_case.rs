use super::{extend_contig, truth, Dedup, Params};
use std::path::PathBuf;
use std::process::Command;
use std::sync::atomic::{AtomicUsize, Ordering};

static NEXT: AtomicUsize = AtomicUsize::new(0);

/// Default-off at the harness core: unchanged defaults count pair records,
/// so the original (pre-MAS) behavior is the default path.
#[test]
fn default_params_keep_original_record_counting() {
    assert_eq!(Params::default().dedup, Dedup::None);
    let truth = truth(12345, 270);
    let pair = (truth[..150].to_vec(), truth[120..270].to_vec());
    let (out, _) = extend_contig(&truth[..150], &vec![pair; 4], &Params::default());
    assert_eq!(out, truth);
}

fn fixture(name: &str) -> PathBuf {
    if name.ends_with("_expected.fa") {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("tests/fixtures/expected")
            .join(name)
    } else {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("tests/fixtures")
            .join(name)
    }
}

/// Default-off equivalence through the real assembler binary: this
/// experiment adds no production code, so the normal empty-environment
/// invocation still produces the frozen expected FASTA byte-identically.
#[test]
fn binary_default_invocation_matches_frozen_fixture() {
    let id = NEXT.fetch_add(1, Ordering::Relaxed);
    let dir = std::env::temp_dir().join(format!("ivanka-mas-default-{}-{id}", std::process::id()));
    std::fs::create_dir(&dir).unwrap();
    let output_path = dir.join("output.fasta");
    let result = Command::new(env!("CARGO_BIN_EXE_ivanka"))
        .env_clear()
        .arg("--reads1")
        .arg(fixture("a_R1.fastq"))
        .arg("--reads2")
        .arg(fixture("a_R2.fastq"))
        .arg("--output")
        .arg(&output_path)
        .args(["--max-pairs", "260", "--max-contigs", "2"])
        .output()
        .unwrap();
    assert!(result.status.success());
    assert_eq!(
        std::fs::read(&output_path).unwrap(),
        std::fs::read(fixture("a_expected.fa")).unwrap()
    );
    std::fs::remove_dir_all(&dir).unwrap();
}
