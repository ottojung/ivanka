//! Run one locked case with the built assembler.
use super::{plan::VARIANTS, sha256::hex};
use std::path::Path;
use std::process::Command;

/// Run one locked case and return its manifest line. The produced files
/// stay in `out` so that a changed output can be inspected.
pub fn run(dir: &Path, case: &str, variant: &str, out: &Path) -> String {
    let reads = dir.join(case);
    let (r1, r2, options): (_, _, &[&str]) = match variant {
        "standard" => ("R1.fastq.gz", "R2.fastq.gz", &[]),
        "plain" => ("R1.fastq", "R2.fastq", &[]),
        _ => (
            "R1.fastq.gz",
            "R2.fastq.gz",
            VARIANTS.iter().find(|v| v.0 == variant).unwrap().1,
        ),
    };
    let fasta = out.join(format!("{case}.{variant}.fasta"));
    let audit = out.join(format!("{case}.{variant}.audit.tsv"));
    let seeds = reads.join("seeds.fasta");
    let options = options.iter().map(|o| match *o {
        "AUDIT" => audit.as_os_str().to_owned(),
        "SEEDS" => seeds.as_os_str().to_owned(),
        _ => o.into(),
    });
    let status = Command::new(env!("CARGO_BIN_EXE_ivanka"))
        .env_clear()
        .arg("--reads1")
        .arg(reads.join(r1))
        .arg("--reads2")
        .arg(reads.join(r2))
        .arg("--output")
        .arg(&fasta)
        .args(options)
        .output()
        .unwrap()
        .status;
    let mut files = vec![(
        "fasta".to_owned(),
        std::fs::read(&fasta).unwrap_or_default(),
    )];
    if let Ok(bytes) = std::fs::read(&audit) {
        files.push(("audit".to_owned(), bytes));
    }
    let digests: Vec<String> = files
        .iter()
        .map(|(n, b)| format!("{n}={}", hex(b)))
        .collect();
    let code = status.code().map_or("signal".to_owned(), |c| c.to_string());
    format!("run\t{case}\t{variant}\t{code}\t{}", digests.join(","))
}
