mod choose;
mod cycle;
mod cycle_state;
mod support;
mod trace;
pub(crate) use choose::{choose_with_molecules, Fork};
pub(crate) use cycle_state::{cycle_cut_keeps_prior_path, CycleTracker};
pub(crate) use support::record_extension_support;
pub(crate) use support::summarize;
#[cfg(feature = "umi-copy-trace")]
pub(crate) use trace::{extension, seed};
#[cfg(test)]
mod test_choose;
#[cfg(test)]
mod test_cycle;
#[cfg(test)]
mod test_cycle_rolling;
#[cfg(test)]
mod test_cycle_state;
