use super::matching::matching;
use super::{weighted, Coordinates};
use std::collections::HashMap;

fn coordinates(entries: &[(u32, u64, u32)]) -> Coordinates {
    let support = entries.iter().map(|&(m, a, _)| (m, a)).collect();
    let copies = entries.iter().map(|&(m, a, c)| ((m, a), c)).collect();
    Coordinates::new(HashMap::from([(0u64, support)]), copies)
}

#[test]
fn amplification_cannot_multiply_independent_evidence() {
    let both = coordinates(&[(1, 10, 800), (2, 11, 800)]);
    assert_eq!(
        (
            matching(&[(1, 10), (1, 11), (2, 10)]),
            matching(&[(1, 10), (2, 10)]),
            matching(&[(1, 10), (1, 11)])
        ),
        (2, 1, 1)
    );
    assert_eq!(
        (
            weighted(&both, 0, 1600, 1600, 15),
            weighted(&both, 1, 1600, 1600, 15)
        ),
        (128, 0)
    );
    assert_eq!(
        weighted(
            &coordinates(&[(1, 10, 800), (2, 10, 800)]),
            0,
            1600,
            1600,
            15
        ),
        64
    );
}
