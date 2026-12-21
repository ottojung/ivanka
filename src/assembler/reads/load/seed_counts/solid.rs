use super::{sampled, visit, HashMap, Sketch, K};

// Count the original sampled windows twice from the already resident
// sequences. The first pass is a bounded upper-bound filter, never an
// estimate used by the assembler. The second pass computes exact counts.
pub(super) fn count(seqs: &[Vec<u8>]) -> HashMap<u64, u32> {
    let windows = sampled(seqs)
        .map(|s| s.len().saturating_sub(K - 1).div_ceil(3))
        .fold(0usize, usize::saturating_add);
    let mut sketch = Sketch::new(windows);
    for s in sampled(seqs) {
        visit(s, |k| sketch.add(k));
    }
    let mut counts = HashMap::new();
    for s in sampled(seqs) {
        visit(s, |k| {
            if sketch.maybe_solid(k) {
                *counts.entry(k).or_insert(0) += 1;
            }
        });
    }
    drop(sketch);
    counts.retain(|_, n| *n >= super::SOLID);
    counts.shrink_to_fit();
    counts
}
