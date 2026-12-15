pub(super) type Variant = (Vec<u8>, usize);

/// Filter the raw later-fork alternates in `out` and keep at most two,
/// additively: they never displace the ordinary phase family.
#[cfg(feature = "late-fork-append-experiment")]
pub(super) fn collect_late(emitted: &[Vec<u8>], ordinary: &[Vec<u8>], out: &mut Vec<Variant>) {
    super::late_select::select(emitted, ordinary, out);
}

#[cfg(not(feature = "late-fork-append-experiment"))]
pub(super) fn collect_late(_emitted: &[Vec<u8>], _ordinary: &[Vec<u8>], _out: &mut Vec<Variant>) {}
