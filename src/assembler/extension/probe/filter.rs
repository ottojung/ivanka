use super::HashSet;

/// Hide reads proven incompatible with the branch. The overhang cache is
/// keyed by the contig suffix only, so filtering stays outside it.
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
        if !blocked.contains(&id) {
            kept.0.push(suffix);
            kept.1.push(id);
        }
    }
    kept
}
