use super::{encode, Index, K};
mod pair;
mod positions;

impl Index<'_> {
    pub(in super::super) fn approximate_pair(&self, pair: &[Vec<u8>]) -> u8 {
        let a = self.positions(&pair[0]);
        let b = self.positions(&pair[3]);
        let c = self.positions(&pair[2]);
        let d = self.positions(&pair[1]);
        pair::cost(&a, &b, pair[3].len()).min(pair::cost(&c, &d, pair[1].len()))
    }
}

#[cfg(test)]
mod tests;
