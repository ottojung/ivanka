use super::HashSet;

/// Hide reads proven incompatible with the branch. The overhang cache is
/// keyed by the contig suffix only, so filtering stays outside it.
///
/// A read and its mate differ in one bit of the original-read ID. A read
/// whose mate is already blocked comes from the same molecule and belongs to
/// the other phase too; hiding it keeps a branch from being dragged back to
/// the mixture majority by its own fragment.
pub(super) fn view<'a>(
    view: (Vec<&'a [u8]>, Vec<u32>),
    blocked: Option<&HashSet<u32>>,
) -> (Vec<&'a [u8]>, Vec<u32>) {
    let Some(blocked) = blocked else {
        return view;
    };
    let (suffixes, ids) = view;
    let mut kept = (Vec::new(), Vec::new());
    for (suffix, id) in suffixes.into_iter().zip(ids) {
        let mate = cfg!(feature = "mate-phase-extension") && blocked.contains(&(id ^ 1));
        if !blocked.contains(&id) && !mate {
            kept.0.push(suffix);
            kept.1.push(id);
        }
    }
    kept
}

#[cfg(test)]
mod tests {
    use super::view;
    use std::collections::HashSet;

    fn reads() -> (Vec<&'static [u8]>, Vec<u32>) {
        (vec![&b"AC"[..], &b"AG"[..]], vec![1, 2])
    }

    #[test]
    fn nothing_blocked_keeps_every_read() {
        assert_eq!(view(reads(), None).1, vec![1, 2]);
    }

    #[cfg(feature = "mate-phase-extension")]
    #[test]
    fn blocked_mates_stay_hidden() {
        let blocked = HashSet::from([0u32]);
        assert_eq!(view(reads(), Some(&blocked)).1, vec![2]);
    }

    #[cfg(not(feature = "mate-phase-extension"))]
    #[test]
    fn mates_are_independent_by_default() {
        let blocked = HashSet::from([0u32]);
        assert_eq!(view(reads(), Some(&blocked)).1, vec![1, 2]);
    }
}
