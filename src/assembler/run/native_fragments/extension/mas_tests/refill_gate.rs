use super::{reads, truth};

/// Refill fail-closes under MAS; default-off still refills.
#[test]
fn refill_fail_closes_under_mas() {
    let seed = truth(31, 90);
    let old = truth(32, 90);
    let novel = truth(33, 90);
    let mut seqs = Vec::new();
    for i in 0..20 {
        let mate = truth(90 + i, 60);
        seqs.extend([
            novel.clone(),
            super::super::rc(&novel),
            mate.clone(),
            super::super::rc(&mate),
        ]);
    }
    let data = reads(seqs);
    let path = std::env::temp_dir().join(format!("ivanka-mas-refill-{}.fa", std::process::id()));
    std::fs::write(&path, [b">seed\n".as_slice(), &seed, b"\n"].concat()).unwrap();
    let mut contigs = vec![seed.clone(), old.clone()];
    super::super::super::recycle::refill::verified(
        &mut contigs,
        &data,
        path.to_str().unwrap(),
        1,
        false,
    )
    .unwrap();
    assert_eq!(contigs, vec![seed.clone(), old.clone(), novel.clone()]);
    let mut contigs = vec![seed.clone(), old];
    let before = contigs.clone();
    super::super::super::recycle::refill::verified(
        &mut contigs,
        &data,
        path.to_str().unwrap(),
        1,
        true,
    )
    .unwrap();
    std::fs::remove_file(path).unwrap();
    assert_eq!(contigs, before);
}
