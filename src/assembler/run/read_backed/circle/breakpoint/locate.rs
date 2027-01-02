use super::SPAN;

/// Accept one bounded, independently unsupported junction in a long cycle.
pub(crate) fn locate(core: &[u8], present: impl FnMut(&[u8]) -> bool) -> Option<usize> {
    if core.len() < 2500 {
        return None;
    }
    run_cut(core, present)
}

/// Cut inside the single run of windows no read covers, so that both new
/// ends are read-supported when the run is at most `SPAN` long. `None` when
/// there is no such run, more than one, or it sits too close to an end.
pub(super) fn run_cut(core: &[u8], mut present: impl FnMut(&[u8]) -> bool) -> Option<usize> {
    let (mut first, mut last, mut count) = (None, None, 0usize);
    for (position, window) in core.windows(SPAN).enumerate() {
        if present(window) {
            continue;
        }
        if last.is_some_and(|previous| position != previous + 1) {
            return None;
        }
        first.get_or_insert(position);
        last = Some(position);
        count += 1;
        if count > 2 * SPAN {
            return None;
        }
    }
    let cut = first?
        + if count <= 32 {
            SPAN / 2
        } else {
            (count + SPAN) / 2
        };
    if count < 3 || cut < SPAN || cut > core.len() - SPAN {
        return None;
    }
    Some(cut)
}
