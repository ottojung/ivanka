pub(super) type Variant = (Vec<u8>, usize);

/// Filter the raw later-fork alternates in `out` and keep at most two,
/// additively: they never displace the ordinary phase family.
pub(super) fn collect_late(_emitted: &[Vec<u8>], _ordinary: &[Vec<u8>], _out: &mut Vec<Variant>) {
    #[cfg(feature = "late-fork-append-experiment")]
    super::late_select::select(_emitted, _ordinary, _out);
}
