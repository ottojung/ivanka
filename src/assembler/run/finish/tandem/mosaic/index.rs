use super::K;
use std::collections::HashMap;

/// Forward 31-mer positions of one reference. A word repeated more than
/// eight times locally cannot anchor a junction.
pub(super) type Positions = HashMap<[u8; K], Vec<usize>>;

pub(super) fn build(reference: &[u8]) -> Positions {
    let mut positions: Positions = HashMap::new();
    for (at, window) in reference.windows(K).enumerate() {
        if !window
            .iter()
            .all(|base| matches!(base, b'A' | b'C' | b'G' | b'T'))
        {
            continue;
        }
        let key: [u8; K] = window.try_into().expect("fixed window");
        let list = positions.entry(key).or_default();
        if list.len() < 8 {
            list.push(at);
        }
    }
    positions
}
