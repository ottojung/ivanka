//! A complementary pair is pure when reads support each side, not both.
pub(super) fn pure_pair<M: Copy + Into<u128>>(masks: &[M], a: usize, b: usize) -> bool {
    let (x, y) = (1u128 << a, 1u128 << b);
    let (mut ax, mut by, mut both) = (0usize, 0usize, 0usize);
    for &mask in masks {
        let subset = mask.into() & (x | y);
        ax += usize::from(subset == x);
        by += usize::from(subset == y);
        both += usize::from(subset == x | y);
    }
    ax > 0 && by > 0 && both * 100 <= masks.len()
}

#[cfg(test)]
mod tests;
