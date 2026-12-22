use super::*;

#[test]
fn protected_seed_is_kept_under_pair_distinctness() {
    let a = path(871, 1200);
    let mut b = a.clone();
    b[1170..].copy_from_slice(&path(493, 30));
    let sampled = sampled(&b).into_iter().collect();
    let select = crate::assembler::ranking::selection::select_supported_contigs_with_kmers;
    let (kept, _) = select(
        vec![a.clone(), b.clone()],
        vec![300, 150],
        16,
        2,
        &sampled,
        None,
    );
    assert_eq!(kept.len(), 2);
    let (kept, _) = select(vec![a, b], vec![300, 150], 16, 0, &sampled, None);
    assert_eq!(kept.len(), 1);
}
