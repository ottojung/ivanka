use super::{repair_secondary, Reads};
use std::fs;

pub(super) fn linear() -> Vec<u8> {
    let mut state = 713u64;
    (0..4000)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            b"ACGT"[(state & 3) as usize]
        })
        .collect()
}

pub(super) fn library(sequence: &[u8]) -> Reads {
    static NEXT: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    let n = NEXT.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let name = format!("ivanka-secondary-{}-{n}", std::process::id());
    let prefix = std::env::temp_dir().join(name);
    let a = prefix.with_extension("r1.fq");
    let b = prefix.with_extension("r2.fq");
    let last = sequence.len() - 150;
    let mut reads = String::new();
    for (i, pos) in (0..=last)
        .step_by(8)
        .chain(std::iter::once(last))
        .enumerate()
    {
        let s = std::str::from_utf8(&sequence[pos..pos + 150]).unwrap();
        reads.push_str(&format!("@p{i}\n{s}\n+\n{}\n", "I".repeat(150)));
    }
    fs::write(&a, &reads).unwrap();
    fs::write(&b, &reads).unwrap();
    let result = Reads::load(a.to_str().unwrap(), b.to_str().unwrap(), None).unwrap();
    fs::remove_file(a).unwrap();
    fs::remove_file(b).unwrap();
    result
}

#[test]
fn secondary_exact_cycle_needs_no_terminal_extension() {
    let sequence = linear();
    let reads = library(&sequence);
    let core = [&sequence[1800..], &sequence[..1800]].concat();
    let cycle = [&core[..], &core[..433]].concat();
    let depth = vec![10; cycle.len() - 30];
    let (_, repaired) = repair_secondary(1, &cycle, &depth, &reads).unwrap();
    assert_eq!(repaired, sequence);
    assert!(repair_secondary(1, &sequence, &vec![10; sequence.len() - 30], &reads).is_none());
}
