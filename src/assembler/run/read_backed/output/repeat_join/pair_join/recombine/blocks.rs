const MERGE: usize = 30;
const MIN_BLOCK: usize = 20;
const MAX_BLOCKS: usize = 8;

/// Left edges of the merged divergence blocks between the two entries.
///
/// Adjacent mismatches within `MERGE` bases belong to one block: a haplotype
/// switch usually differs over a short stretch, not one isolated base.
pub(super) fn boundaries(secondary: &[u8], primary: &[u8], offset: isize) -> Vec<usize> {
    let start = offset.max(0).max(0) as usize;
    let end = (primary.len() as isize + offset)
        .min(secondary.len() as isize)
        .max(0) as usize;
    let mut blocks: Vec<(usize, usize)> = Vec::new();
    let mut current: Option<(usize, usize)> = None;
    for i in start..end {
        let j = (i as isize - offset) as usize;
        if secondary[i] != primary[j] {
            current = Some(match current {
                None => (i, i),
                Some((left, _)) => (left, i),
            });
        } else if let Some(block) = current.take() {
            push(&mut blocks, block);
        }
    }
    if let Some(block) = current {
        push(&mut blocks, block);
    }
    blocks
        .into_iter()
        .filter(|(left, right)| right - left + 1 >= MIN_BLOCK)
        .take(MAX_BLOCKS)
        .map(|(left, _)| left)
        .collect()
}

fn push(blocks: &mut Vec<(usize, usize)>, block: (usize, usize)) {
    if let Some(last) = blocks.last_mut() {
        if block.0 - last.1 <= MERGE {
            last.1 = block.1;
            return;
        }
    }
    blocks.push(block);
}
