use super::{encode, Index, K};

impl Index<'_> {
    // Existence of a complete, inward-facing pair at any positions.
    // Unlike paired(), repeated exact placements need not be unique.
    fn any_inward(&self, left: &[u8], right: &[u8]) -> bool {
        let (Some(a), Some(b)) = (
            left.get(..K).and_then(encode),
            right.get(..K).and_then(encode),
        ) else {
            return false;
        };
        let (Some(xs), Some(ys)) = (self.locations.get(&a), self.locations.get(&b)) else {
            return false;
        };
        for &x in xs {
            if self.sequence.get(x..x + left.len()) != Some(left) {
                continue;
            }
            let start = ys.partition_point(|&y| y < x);
            for &y in &ys[start..] {
                if y + right.len() - x > 2000 {
                    break;
                }
                if self.sequence.get(y..y + right.len()) == Some(right) {
                    return true;
                }
            }
        }
        false
    }

    pub(in super::super) fn any_paired(&self, pair: &[Vec<u8>]) -> bool {
        self.any_inward(&pair[0], &pair[3]) || self.any_inward(&pair[2], &pair[1])
    }
}

#[cfg(test)]
mod tests;
