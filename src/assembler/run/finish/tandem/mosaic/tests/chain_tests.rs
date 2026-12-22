use super::{anchor, chain, index, sequence};

#[test]
fn a_shared_block_forms_one_collinear_chain() {
    let shared = sequence(600, 5);
    let contig = [sequence(300, 1), shared.clone(), sequence(300, 2)].concat();
    let reference = [sequence(400, 3), shared, sequence(400, 4)].concat();
    let positions = index::build(&reference);
    let mut anchors = Vec::new();
    assert!(anchor::collect(&contig, &positions, &mut anchors).is_some());
    let found = chain::best(&mut anchors, false).expect("one chain");
    assert_eq!((found.a0, found.b0), (300, 400));
    // A chance match may extend the block by a few bases.
    assert!(found.a1 >= 900 && found.a1 <= 908);
    assert!(found.b1 >= 1000 && found.b1 <= 1008);
    assert!(!found.reverse);
}
