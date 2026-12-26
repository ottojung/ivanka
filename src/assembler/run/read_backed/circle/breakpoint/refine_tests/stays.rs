use super::*;

#[test]
fn fully_supported_neighbourhood_keeps_the_dip() {
    let body = dna(11, 4000);
    let doubled = [&body[..], &body].concat();
    let present = |w: &[u8]| doubled.windows(SPAN).any(|g| g == w);
    assert_eq!(refine(&body, 1234, present), 1234);
}

/// A junction farther than `RADIUS` does not pull the cut.
#[test]
fn junction_out_of_reach_keeps_the_dip() {
    let (core, at, present) = looped(2000);
    let dip = at + 21 + RADIUS + 3 * SPAN;
    assert_eq!(refine(&core, dip, &present), dip);
}

/// A read-free run cut off by the edge of the stretch is not whole.
#[test]
fn run_at_the_edge_of_reach_keeps_the_dip() {
    let (core, at, present) = looped(2000);
    let dip = at + 21 + RADIUS + SPAN;
    assert_eq!(refine(&core, dip, &present), dip);
}

/// Two separate read-free runs are ambiguous.
#[test]
fn two_runs_keep_the_dip() {
    let (core, at, present) = looped(2000);
    let mut other = core.clone();
    other[at + 200] = if other[at + 200] == b'A' { b'C' } else { b'A' };
    let dip = at + 100;
    assert_eq!(refine(&other, dip, &present), dip);
}
