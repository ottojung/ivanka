//! Consume the tolerant pair-prefix multiplicity as an independence check.
//!
//! The sealed v22 classifier called a component amplification-dominated at
//! most three molecules or one molecule holding half its reads. Prefix
//! components are the UMI-free analogue of molecules, so the same bounds
//! decide whether a supplementary path's support is one amplified family.
use super::tolerant::{support, Summary};
use super::{Index, Reads};

#[cfg(test)]
mod tests;

pub(crate) struct Decision {
    pub(crate) dominated: bool,
    pub(crate) baseline: bool,
    pub(crate) selected: bool,
}

pub(crate) fn dominated(summary: &Summary) -> bool {
    summary.pairs > 0 && (summary.distinct <= 3 || summary.max_multiplicity * 2 >= summary.pairs)
}

pub(crate) fn decide(summary: &Summary, baseline: bool) -> Decision {
    let dominated = dominated(summary);
    Decision {
        dominated,
        baseline,
        selected: baseline && !dominated,
    }
}

pub(crate) fn line(component: usize, summary: &Summary, decision: &Decision) -> String {
    format!(
        "IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION component={component} pairs={} fragments={} copies={} dominated={} baseline={} selected={}",
        summary.pairs,
        summary.distinct,
        summary.max_multiplicity,
        decision.dominated,
        decision.baseline,
        decision.selected
    )
}

pub(crate) fn selected(component: usize, index: &Index<'_>, reads: &Reads, baseline: bool) -> bool {
    let summary = support(index, reads);
    let decision = decide(&summary, baseline);
    eprintln!("{}", line(component, &summary, &decision));
    decision.selected
}
