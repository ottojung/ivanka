use super::{pair, reads, run, truth};

/// C3: a same-truth mate shuffle gives the extending read partners with
/// distinct contig loci, so naive anchor counting sees five loci. The
/// complete-join witness refuses them: a partner that does not reconstruct
/// the candidate is not pairing-coherent evidence. Same-truth shuffles are
/// otherwise indistinguishable, so the option stays default-off.
#[test]
fn shuffled_partners_do_not_anchor() {
    let truth = truth(12345, 270);
    let starts = [0, 7, 30, 60, 90];
    let mut seqs = Vec::new();
    for start in starts {
        seqs.extend(pair(&truth[start..start + 150], &truth[120..270]));
    }
    let reads = reads(seqs);
    let candidates = vec![(truth[..270].to_vec(), starts.len())];
    assert_eq!(
        run(&truth[..150], &candidates, &reads, true),
        vec![truth[..150].to_vec()]
    );
}
