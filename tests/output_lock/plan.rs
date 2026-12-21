//! The locked runs: every case with no options (the MiCall invocation),
//! the plain-FASTQ copies, and option variants on the 2,000-pair seed-0 cases.

pub const VARIANTS: [(&str, &[&str]); 8] = [
    ("audit", &["--unphased-snv-audit", "AUDIT"]),
    ("seeds", &["--seeds", "SEEDS"]),
    ("seeds-mas", &["--seeds", "SEEDS", "--mas-anchor"]),
    ("mas", &["--mas-anchor"]),
    ("contigs1", &["--max-contigs", "1"]),
    ("contigs3", &["--max-contigs", "3"]),
    ("pairs400", &["--max-pairs", "400"]),
    ("pairs120", &["--max-pairs", "120"]),
];

/// (case, variant) pairs in a fixed order.
pub fn plan(cases: &[String], plain: &[String]) -> Vec<(String, String)> {
    let mut runs = Vec::new();
    for case in cases {
        runs.push((case.clone(), "standard".to_owned()));
        if plain.contains(case) {
            runs.push((case.clone(), "plain".to_owned()));
        }
        if case.ends_with("-s000-p02000") {
            for (variant, _) in VARIANTS {
                runs.push((case.clone(), variant.to_owned()));
            }
        }
    }
    runs
}
