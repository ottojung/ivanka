//! Seeding, scoring and rescue each read a bounded number of pairs. Over a
//! file sorted by strain, a file-order prefix holds one strain only, so the
//! same reads in another order used to assemble differently.
use super::{command, Fixture};
use crate::support::sample::{fastq, pairs};

#[test]
fn reads_sorted_by_strain_assemble_like_shuffled_reads() {
    let mut pairs = pairs();
    let case = Fixture::new();
    let mut outputs = Vec::new();
    for sorted in [false, true] {
        if sorted {
            pairs.sort_by_key(|p| p.0);
        }
        let reads: Vec<_> = pairs.iter().map(|p| (p.1.clone(), p.2.clone())).collect();
        let r1 = case.write("r1.fastq", &fastq(&reads, 1));
        let r2 = case.write("r2.fastq", &fastq(&reads, 2));
        let status = command()
            .arg("--reads1")
            .arg(&r1)
            .arg("--reads2")
            .arg(&r2)
            .arg("--output")
            .arg(case.path("output.fasta"))
            .status()
            .unwrap();
        assert!(status.success());
        outputs.push(case.output());
    }
    assert!(!outputs[0].is_empty());
    assert_eq!(outputs[0], outputs[1], "read order changed the assembly");
}
