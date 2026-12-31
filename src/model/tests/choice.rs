use super::{genome, io, mutate, pick, place, reads, select};

#[test]
fn drops_a_variant_no_read_supports() {
    let a = genome(3000, 2);
    let b = mutate(&a, 50);
    assert_eq!(pick(&[a.clone(), b], &reads(&a, 300, 0)), [0]);
}

/// Each mate pays for where its read starts, but a pair pays its mixture
/// weight once: when the start was paid per mate, two halves of a genome
/// (each half as long, each half the weight) scored better than the genome.
#[test]
fn prefers_a_whole_genome_to_its_two_halves() {
    let a = genome(6000, 3);
    let (left, right) = (a[..3000].to_vec(), a[3000..].to_vec());
    assert_eq!(pick(&[left, right, a.clone()], &reads(&a, 400, 0)), [2]);
}

/// The prune drops a contig that owns 4% of the pairs, keeps one that
/// owns 8% (a real minor strain of a mixture).
#[test]
fn prunes_a_four_percent_contig_but_keeps_an_eight_percent_one() {
    let a = genome(3000, 4);
    let b = mutate(&a, 40);
    let kept = |minor: usize| {
        let seqs = [reads(&a, 400 - minor, 0), reads(&b, minor, 7)].concat();
        let pairs = io::pairs(&seqs);
        select::prune(&place::table(&[a.clone(), b.clone()], &pairs), vec![0, 1])
    };
    assert_eq!(kept(16), [0]);
    assert_eq!(kept(32), [0, 1]);
}
