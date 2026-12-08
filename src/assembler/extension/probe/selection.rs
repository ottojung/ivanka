#[cfg(feature = "experimental-pair-linked-extension")]
use super::choose_linked_extension;
#[cfg(not(feature = "experimental-pair-linked-extension"))]
use super::choose_with_limit;
use super::{HashSet, View, MAX_EXTENSION};

pub(super) fn choose(
    view: &View<'_>,
    _history: &HashSet<u32>,
    min_cov: usize,
    min_ratio: usize,
) -> Vec<u8> {
    #[cfg(feature = "experimental-pair-linked-extension")]
    {
        choose_linked_extension(
            &view.0,
            &view.1,
            _history,
            min_cov,
            min_ratio,
            MAX_EXTENSION,
        )
    }
    #[cfg(not(feature = "experimental-pair-linked-extension"))]
    {
        choose_with_limit(&view.0, min_cov, min_ratio, MAX_EXTENSION)
    }
}
