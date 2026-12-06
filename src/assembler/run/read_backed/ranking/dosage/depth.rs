pub(super) fn median(values: &mut [u32]) -> f64 {
    values.sort_unstable();
    let n = values.len();
    if n == 0 {
        return 0.0;
    }
    if n % 2 == 1 {
        values[n / 2] as f64
    } else {
        (values[n / 2 - 1] as f64 + values[n / 2] as f64) / 2.0
    }
}
pub(super) fn ratio(duplicated: &mut [u32], unique: &mut [u32]) -> Option<f64> {
    let (a, b) = (median(duplicated), median(unique));
    if b <= 0.0 {
        return None;
    }
    Some(a / b)
}
