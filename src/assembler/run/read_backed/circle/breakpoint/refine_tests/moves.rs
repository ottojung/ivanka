use super::*;

/// The observed case: the dip centre lands a few bases before R.
#[test]
fn dip_just_before_the_repeat_moves_into_it() {
    let (core, at, present) = looped(2000);
    let cut = refine(&core, at - 8, &present);
    assert!((at..at + 43).contains(&cut), "cut {cut}, repeat at {at}");
    assert!(ends_covered(&core, cut, &present));
}

/// The junction is found anywhere within `RADIUS` on either side.
#[test]
fn reach_is_the_same_on_both_sides() {
    let (core, at, present) = looped(2000);
    for dip in [at + 21 - (RADIUS - 10), at + 21 + (RADIUS - 10)] {
        let cut = refine(&core, dip, &present);
        assert!((at..at + 43).contains(&cut), "dip {dip}, cut {cut}");
    }
}

/// The search wraps across the cycle's own seam.
#[test]
fn junction_across_the_cycle_seam_is_found() {
    let (core, at, present) = looped(10);
    let cut = refine(&core, core.len() - 40, &present);
    assert!((at..at + 43).contains(&cut), "cut {cut}");
    assert!(ends_covered(&core, cut, &present));
}
