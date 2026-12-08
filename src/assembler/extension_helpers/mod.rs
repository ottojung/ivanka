mod choose;
mod cycle;
mod cycle_state;
mod support;
mod trace;
#[cfg(not(feature = "experimental-pair-linked-extension"))]
pub(crate) use choose::choose_extension;
#[cfg(feature = "experimental-pair-linked-extension")]
pub(crate) use choose::choose_linked_extension;
pub(crate) use cycle_state::{cycle_cut_keeps_prior_path, CycleTracker};
pub(crate) use support::record_extension_support;
pub(crate) use trace::summarize;
#[cfg(test)]
mod test_choose;
#[cfg(test)]
mod test_cycle;
#[cfg(test)]
mod test_cycle_rolling;
#[cfg(test)]
mod test_cycle_state;
