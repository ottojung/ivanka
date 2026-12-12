use super::Entry;
pub(super) use super::{fasta_seeds, rolling_canonical_kmers};
use guard::{keys, removable, seed_sets, Keys};
use std::io;
mod guard;
#[cfg(test)]
mod tests;
#[cfg(test)]
mod tests_extra;

fn consolidate_with_seeds(entries: &mut Vec<Entry>, seeds: &[Keys]) {
    let seqs = entries
        .iter()
        .map(|(_, seq)| seq.clone())
        .collect::<Vec<_>>();
    let sets = seqs.iter().map(|seq| keys(seq)).collect::<Vec<_>>();
    let mut alive = vec![true; entries.len()];
    loop {
        let mut order = (1..entries.len()).filter(|&i| alive[i]).collect::<Vec<_>>();
        order.sort_by_key(|&i| (seqs[i].len(), entries[i].0.clone()));
        let Some(i) = order
            .into_iter()
            .find(|&i| removable(i, &seqs, &sets, &alive, seeds))
        else {
            break;
        };
        alive[i] = false;
    }
    let mut index = 0;
    entries.retain(|_| {
        index += 1;
        alive[index - 1]
    });
}

pub(super) fn consolidate(entries: &mut Vec<Entry>, path: Option<&str>) -> io::Result<()> {
    let seeds = match path {
        Some(path) => seed_sets(path)?,
        None => Vec::new(),
    };
    consolidate_with_seeds(entries, &seeds);
    Ok(())
}
