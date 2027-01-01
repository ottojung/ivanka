//! Keep only gaps that are narrow, interior and supported on both flanks.
use super::{FLANK, INSERT_MAX, SHARE};

pub(super) fn compare(
    best: Option<usize>,
    left: &[usize],
    right: &[usize],
    (start, end): (usize, usize),
    total: usize,
    length: usize,
) -> Option<usize> {
    if end - start > INSERT_MAX || start < FLANK || end + FLANK > length {
        return best;
    }
    // No pair constrains the gap interior. Keep the stronger flank intact
    // and trim the weaker one at the adjacent gap edge.
    let point = if right[start] >= left[start] {
        start
    } else {
        end
    };
    let balance = left[point].min(right[point]);
    if balance * SHARE < total {
        return best;
    }
    match best {
        Some(old) if left[old].min(right[old]) >= balance => Some(old),
        _ => Some(point),
    }
}

#[cfg(test)]
mod tests {
    use super::{compare, INSERT_MAX};

    #[test]
    fn a_gap_of_exactly_insert_max_with_a_fifth_on_each_side_splits() {
        let gap = |width: usize, each: usize| {
            let (mut left, mut right) = (vec![0; 5002], vec![0; 5002]);
            (left[1000], right[1000]) = (each, each);
            compare(None, &left, &right, (1000, 1000 + width), 100, 5000)
        };
        assert_eq!(gap(INSERT_MAX, 20), Some(1000));
        assert_eq!(gap(INSERT_MAX + 1, 20), None);
        assert_eq!(gap(INSERT_MAX, 19), None);
    }
}
