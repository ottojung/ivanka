use super::support::{fixture, Fixture};

#[test]
fn max_pairs_zero_stops_before_loading_reads() {
    let case = Fixture::new();
    assert!(case.run("a", &["--max-pairs", "0"]).status.success());
    assert!(case.output().is_empty());
}

#[test]
fn max_pairs_one_does_not_form_a_supported_assembly() {
    let case = Fixture::new();
    assert!(case.run("a", &["--max-pairs", "1"]).status.success());
    assert!(case.output().is_empty());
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

#[test]
fn larger_contig_budget_does_not_replace_dominant_a() {
    let case = Fixture::new();
    assert!(case.run("a", &["--max-contigs", "16"]).status.success());
    assert_eq!(
        case.output(),
        std::fs::read(fixture("a_expected.fa")).unwrap()
    );
}

#[test]
fn larger_contig_budget_does_not_replace_dominant_b() {
    let case = Fixture::new();
    assert!(case.run("b", &["--max-contigs", "16"]).status.success());
    assert_eq!(
        case.output(),
        std::fs::read(fixture("b_expected.fa")).unwrap()
    );
}
