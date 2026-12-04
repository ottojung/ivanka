/// Insertion order groups locations by candidate. Compact only groups
/// with at most eight local placements, preserving the order.
pub(super) fn retain_local(loci: &mut Vec<(usize, usize)>) -> bool {
    let mut start = 0;
    let mut kept = 0;
    while start < loci.len() {
        let candidate = loci[start].0;
        let mut end = start + 1;
        while end < loci.len() && loci[end].0 == candidate {
            end += 1;
        }
        if end - start <= 8 {
            loci.copy_within(start..end, kept);
            kept += end - start;
        }
        start = end;
    }
    loci.truncate(kept);
    !loci.is_empty()
}
