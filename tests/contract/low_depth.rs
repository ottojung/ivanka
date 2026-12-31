use super::support::{fixture, Fixture};

#[test]
fn unseeded_low_depth_succeeds_with_empty_fasta() {
    let case = Fixture::new();
    let result = case.run("a", &["--max-pairs", "1"]);
    assert!(result.status.success());
    assert!(case.path("output.fasta").is_file());
    assert!(case.output().is_empty());
}

#[test]
fn overly_long_reads_are_not_silently_discarded() {
    let case = Fixture::new();
    let sequence = "A".repeat(65536);
    let record = format!("@pair/1\n{sequence}\n+\n{}\n", "I".repeat(65536));
    let mate = record.replace("@pair/1", "@pair/2");
    let a = case.write("r1.fastq", record.as_bytes());
    let b = case.write("r2.fastq", mate.as_bytes());
    let result = case.run_paths(&a, &b, &["--max-pairs", "1"]);
    assert!(!result.status.success());
    assert!(String::from_utf8_lossy(&result.stderr).contains("65535"));
}

/// Ten pairs are too thin for the ordinary or the thin seed floor, so they
/// take the last floor: what they build must be a piece of the full answer.
#[test]
fn max_pairs_ten_builds_only_a_piece_of_the_full_assembly() {
    let case = Fixture::new();
    assert!(case.run("a", &["--max-pairs", "10"]).status.success());
    let full = String::from_utf8(std::fs::read(fixture("a_expected.fa")).unwrap()).unwrap();
    let full: String = full.lines().filter(|l| !l.starts_with('>')).collect();
    let rc = |s: &str| -> String {
        s.chars()
            .rev()
            .map(|c| match c {
                'A' => 'T',
                'C' => 'G',
                'G' => 'C',
                _ => 'A',
            })
            .collect()
    };
    let out = String::from_utf8(case.output()).unwrap();
    let pieces: Vec<&str> = out.lines().filter(|l| !l.starts_with('>')).collect();
    assert!(!pieces.is_empty());
    for piece in pieces {
        assert!(full.contains(piece) || full.contains(&rc(piece)), "{piece}");
    }
}
