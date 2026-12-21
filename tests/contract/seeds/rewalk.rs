//! Every seed inside the accepted contig used to be extended again, so one
//! 3 kb genome cost about fifty full walks that each returned the same
//! contig. Seeds it already holds now cost one hash probe each.
use super::Fixture;
use crate::support::{command, sample};

#[test]
fn seeds_inside_an_accepted_contig_are_not_walked_again() {
    let reads: Vec<_> = sample::pairs()
        .into_iter()
        .filter(|p| p.0 == 0)
        .map(|p| (p.1, p.2))
        .collect();
    let case = Fixture::new();
    let r1 = case.write("r1.fastq", &sample::fastq(&reads, 1));
    let r2 = case.write("r2.fastq", &sample::fastq(&reads, 2));
    let run = command()
        .arg("--reads1")
        .arg(&r1)
        .arg("--reads2")
        .arg(&r2)
        .arg("--output")
        .arg(case.path("output.fasta"))
        .output()
        .unwrap();
    assert!(run.status.success());
    let log = String::from_utf8_lossy(&run.stderr);
    let walks = log.lines().filter(|l| l.starts_with("candidate ")).count();
    assert!(
        (1..=5).contains(&walks),
        "{walks} primary walks for one genome"
    );
    assert!(!case.output().is_empty());
}
