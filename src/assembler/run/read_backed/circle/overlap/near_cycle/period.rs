// A long exact prefix repeat supports the cycle length, even when the
// redundant extension beyond that repeat is not an exact suffix.
pub(super) fn period(sequence: &[u8]) -> Option<usize> {
    const PREFIX: usize = 256;
    const MIN_CORE: usize = 2500;
    if sequence.len() < MIN_CORE + 513 {
        return None;
    }
    let prefix = &sequence[..PREFIX];
    let mut offsets =
        (MIN_CORE..sequence.len() - 512).filter(|&i| sequence.get(i..i + PREFIX) == Some(prefix));
    let offset = offsets.next()?;
    offsets.next().is_none().then_some(offset)
}
