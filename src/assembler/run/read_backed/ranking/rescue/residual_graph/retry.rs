/// Seed sources tried per recovery. The default arm keeps the historical
/// single attempt; the experiment retries the unchanged stages on failure.
#[cfg(feature = "residual-alt-retry-experiment")]
pub(super) const ATTEMPTS: usize = 3;
#[cfg(not(feature = "residual-alt-retry-experiment"))]
pub(super) const ATTEMPTS: usize = 1;

/// Attempt at most `limit` ranked items in order, stopping at the first
/// success. The bound keeps the retry cost predictable on a failed recovery.
pub(super) fn first_success<T>(
    items: &[usize],
    limit: usize,
    mut attempt: impl FnMut(usize) -> Option<T>,
) -> Option<(usize, T)> {
    items
        .iter()
        .take(limit)
        .find_map(|&item| attempt(item).map(|value| (item, value)))
}

#[cfg(test)]
mod tests {
    use super::{first_success, ATTEMPTS};

    #[test]
    fn stops_at_the_first_success_and_never_exceeds_the_limit() {
        let items = [4, 7, 9, 11];
        let mut seen = Vec::new();
        let got = first_success(&items, 3, |i| {
            seen.push(i);
            (i == 9).then_some(i * 2)
        });
        assert_eq!(got, Some((9, 18)));
        assert_eq!(seen, vec![4, 7, 9]);
    }

    #[test]
    fn one_attempt_is_the_historical_behavior() {
        let items = [4, 7, 9];
        let got = first_success(&items, 1, |i| (i == 7).then_some(i));
        assert_eq!(got, None);
        assert_eq!(
            ATTEMPTS,
            if cfg!(feature = "residual-alt-retry-experiment") {
                3
            } else {
                1
            }
        );
    }
}
