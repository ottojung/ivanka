//! Monotone transformation of absolute log-distance avoids libm in the
//! frozen portable executable. exp(4*cost) = target_ratio^4 * prior_ratio.
fn ratio(a: f64, b: f64) -> f64 {
    a.max(b) / a.min(b)
}
pub(super) fn compare(n: f64, target: f64, previous: f64) -> f64 {
    let r = ratio(n, target);
    let square = r * r;
    square * square * ratio(n, previous)
}

#[cfg(test)]
mod tests {
    use super::compare;
    #[test]
    fn transformed_distance_prefers_abundance_consistency() {
        assert_eq!(compare(25., 25., 25.), 1.);
        assert_eq!(compare(50., 25., 25.), compare(12.5, 25., 25.));
        assert!(compare(26., 25., 50.) < compare(50., 25., 50.));
    }
}
