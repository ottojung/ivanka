//! The corpus is regenerated from the synthetic benchmark generator.
use std::path::{Path, PathBuf};
use std::process::Command;

pub struct Corpus {
    pub dir: PathBuf,
    /// One `input<TAB>case<TAB>file<TAB>sha256` line per input file.
    pub inputs: Vec<String>,
}

pub fn generate() -> Corpus {
    let root = Path::new(env!("CARGO_MANIFEST_DIR"));
    let dir = Path::new(env!("CARGO_TARGET_TMPDIR")).join("output-lock-corpus");
    if dir.exists() {
        std::fs::remove_dir_all(&dir).unwrap();
    }
    let python = std::env::var("IVANKA_LOCK_PYTHON").unwrap_or_else(|_| "python3".into());
    let output = Command::new(python)
        .arg(root.join("tests/output_lock/generate.py"))
        .arg(root)
        .arg(&dir)
        .output()
        .expect("the output lock needs python3 to regenerate its corpus");
    assert!(
        output.status.success(),
        "corpus generation failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let inputs = String::from_utf8(output.stdout).unwrap();
    Corpus {
        dir,
        inputs: inputs.lines().map(str::to_owned).collect(),
    }
}

/// Every case directory in name order.
pub fn cases(corpus: &Corpus) -> Vec<String> {
    let mut names: Vec<String> = corpus
        .inputs
        .iter()
        .map(|line| line.split('\t').nth(1).unwrap().to_owned())
        .collect();
    names.dedup();
    names
}
