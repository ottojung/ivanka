//! Exact original-pair compatibility counts on the proposed two-path set.
#[derive(Default)]
pub(super) struct Fit {
    pub(super) union: usize,
    pub(super) first_only: usize,
    pub(super) second_only: usize,
    pub(super) novel: usize,
    pub(super) lost_primary: usize,
}

impl Fit {
    pub(super) fn count(hist: &[(u16, usize)], a: usize, b: usize, primary: usize) -> Self {
        let (x, y, p) = (1u16 << a, 1u16 << b, 1u16 << primary);
        let mut out = Self::default();
        for &(mask, n) in hist {
            let subset = mask & (x | y);
            out.union += usize::from(subset != 0) * n;
            out.first_only += usize::from(subset == x) * n;
            out.second_only += usize::from(subset == y) * n;
            out.novel += usize::from(subset != 0 && mask & p == 0) * n;
            out.lost_primary += usize::from(subset == 0 && mask & p != 0) * n;
        }
        out
    }

    pub(super) fn admissible(&self, total: usize, placed: usize) -> bool {
        let denom = if placed * 3 >= total * 2 {
            placed
        } else {
            total
        };
        self.union * 100 >= placed * 95
            && self.first_only.min(self.second_only) * 100 >= denom * 15
            && self.novel * 100 >= denom * 15
            && self.lost_primary * 100 <= total * 2
    }
    pub(super) fn conditional_admissible(&self, total: usize, placed: usize) -> bool {
        let informative = self.first_only + self.second_only;
        let smaller = self.first_only.min(self.second_only);
        self.union * 100 >= placed * 95
            && smaller * 100 >= informative * 15
            && smaller * 100 >= total * 5
            && self.novel * 100 >= total * 5
            && self.lost_primary * 100 <= total * 2
    }
}
