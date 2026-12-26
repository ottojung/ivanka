use super::words::Words;

/// At most this share (per mille) of placed pairs may place on a dropped
/// contig and on no other kept one: a recombinant with real junctions keeps
/// the pairs that span them, an assembly mosaic has next to none.
const UNIQUE_PER_MILLE: usize = 1;

/// Which contigs stay. `masks` is asked for only when some contig could go.
pub(super) fn keep(seqs: &[&[u8]], masks: impl FnOnce() -> Option<Vec<u64>>) -> Vec<bool> {
    let n = seqs.len();
    let mut words = Words::new(seqs);
    let mut keep = vec![true; n];
    if !(0..n).any(|i| words.open(i, &keep)) {
        return keep;
    }
    let Some(masks) = masks() else {
        return keep;
    };
    let floor = masks.iter().filter(|&&m| m != 0).count() * UNIQUE_PER_MILLE / 1000;
    let placed = |i: usize| masks.iter().filter(|&&m| m >> i & 1 == 1).count();
    loop {
        let bits: u64 = (0..n).filter(|&i| keep[i]).map(|i| 1u64 << i).sum();
        let alone = |i: usize| masks.iter().filter(|&&m| m & bits == 1 << i).count();
        for i in 0..n { eprintln!("IVANKA_DCDBG i={i} len={} open={} alone={} placed={}", seqs[i].len(), words.open(i, &keep), alone(i), placed(i)); }
        let Some(i) = (0..n)
            .filter(|&i| words.open(i, &keep) && alone(i) <= floor)
            .min_by_key(|&i| (alone(i), placed(i), std::cmp::Reverse(i)))
        else {
            return keep;
        };
        eprintln!(
            "IVANKA_CONTAINED_ALONE contig={i} pairs={} floor={floor}",
            alone(i)
        );
        keep[i] = false;
        words.remove(i);
    }
}
