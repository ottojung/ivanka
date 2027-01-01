//! A walk that ran around a cycle, or past a terminal repeat, onto its own
//! start carries that start twice. Offer the candidate without its repeated
//! end too, so the score, not a cutoff, decides whether the copy is needed.
//! Only with `IVANKA_MODEL_WRAPTRIM` set (a screen of docs/model-core.md,
//! step 4); the report never changes the output.

/// Shortest repeated end that counts as a wrap.
const MIN_WRAP: usize = 64;

/// Longest exact repeat of the start at the end, at most half the contig.
fn wrap(seq: &[u8]) -> Option<usize> {
    (MIN_WRAP..=seq.len() / 2)
        .rev()
        .find(|&n| seq[..n] == seq[seq.len() - n..])
}

/// Add, for each candidate that ends on a copy of its start, the candidate
/// without that copy.
pub(crate) fn unwrap(all: &mut Vec<Vec<u8>>) {
    if std::env::var_os("IVANKA_MODEL_WRAPTRIM").is_none() {
        return;
    }
    add_unwrapped(all);
}

fn add_unwrapped(all: &mut Vec<Vec<u8>>) {
    for i in 0..all.len() {
        if let Some(n) = wrap(&all[i]) {
            let trimmed = all[i][..all[i].len() - n].to_vec();
            if !all.contains(&trimmed) {
                all.push(trimmed);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{add_unwrapped, wrap, MIN_WRAP};

    #[test]
    fn a_repeated_start_at_the_end_is_offered_without_it() {
        let mut x = 11u64;
        let core: Vec<u8> = (0..300)
            .map(|_| {
                x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
                b"ACGT"[(x >> 62) as usize]
            })
            .collect();
        let wrapped = [&core[..], &core[..100]].concat();
        assert_eq!(wrap(&wrapped), Some(100));
        assert_eq!(wrap(&[&core[..], &core[..MIN_WRAP - 1]].concat()), None);
        let mut all = vec![wrapped, core.clone()];
        add_unwrapped(&mut all);
        // The trimmed copy is already there, so nothing is added twice.
        assert_eq!(all.len(), 2);
        let mut all = vec![[&core[..], &core[..100]].concat()];
        add_unwrapped(&mut all);
        assert_eq!(all[1], core);
    }
}
