//! One stderr line for the default-off tolerant pair-prefix diagnostic.
use super::{support, Index, Reads};

pub(crate) fn line(component: usize, index: &Index<'_>, reads: &Reads) -> String {
    let s = support(index, reads);
    format!(
        "IVANKA_COMPONENT_PAIR_PREFIX_TOLERANT component={component} pairs={} distinct={} max={} dup5={} amplified={} low_depth={}",
        s.pairs,
        s.distinct,
        s.max_multiplicity,
        s.dup5_pairs,
        s.amplified(),
        s.low_depth()
    )
}
