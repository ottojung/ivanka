//! Attribution trace for the rescue pair search (diagnostic build only).
use super::support::Fit;

fn digest(sequence: &[u8]) -> u64 {
    let mut hash = 0xcbf2_9ce4_8422_2325u64;
    for &base in sequence {
        hash ^= u64::from(base);
        hash = hash.wrapping_mul(0x0000_0100_0000_01b3);
    }
    hash
}

pub(super) fn state(
    seqs: &[Vec<u8>],
    total: usize,
    placed: usize,
    baseline: usize,
    hist: &[(u16, usize)],
) {
    let pool: Vec<String> = seqs
        .iter()
        .enumerate()
        .map(|(i, s)| format!("{i}:{}:{:016x}", s.len(), digest(s)))
        .collect();
    eprintln!(
        "IVANKA_ATTR_STATE pool=[{}] total={total} placed={placed} baseline={baseline} hist={hist:?}",
        pool.join(",")
    );
}

pub(super) fn replacement(a: usize, b: usize, fit: &Fit, baseline: usize, split: bool) -> bool {
    let lost_replacement = cfg!(feature = "haplotype-owner-loss-free") && a != 0 && fit.lost > 0;
    eprintln!(
        "IVANKA_ATTR_PAIR a={a} b={b} union={} smaller={} novel={} lost={} baseline={baseline} split_ok={split} lost_replacement={lost_replacement}",
        fit.union, fit.smaller, fit.novel, fit.lost
    );
    lost_replacement
}
