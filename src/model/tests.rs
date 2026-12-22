use super::{place, sample, select};

fn genome(len: usize, seed: u64) -> Vec<u8> {
    let mut x = seed;
    (0..len)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 33) as usize % 4]
        })
        .collect()
}

fn mutate(seq: &[u8], every: usize) -> Vec<u8> {
    let mut out = seq.to_vec();
    for i in (every / 2..out.len()).step_by(every) {
        out[i] = if out[i] == b'A' { b'C' } else { b'A' };
    }
    out
}

/// Pairs tiled across `seq`, stored as the loader stores them.
fn reads(seq: &[u8], count: usize, offset: usize) -> Vec<Vec<u8>> {
    let mut seqs = Vec::new();
    for k in 0..count {
        let start = (offset + k * 37) % (seq.len() - 400);
        let (r1, r2) = (
            seq[start..start + 150].to_vec(),
            super::cost::rc(&seq[start + 250..start + 400]),
        );
        for read in [r1, r2] {
            seqs.push(super::cost::rc(&read));
            seqs.insert(seqs.len() - 1, read);
        }
    }
    seqs
}

fn pick(contigs: &[Vec<u8>], seqs: &[Vec<u8>]) -> Vec<usize> {
    let pairs = sample::pairs(seqs);
    let table = place::table(contigs, &pairs);
    select::choose(contigs, &table, pairs.len()).0
}

#[test]
fn keeps_both_strains_of_a_mixture() {
    let a = genome(3000, 1);
    let b = mutate(&a, 50);
    let mut seqs = reads(&a, 300, 0);
    seqs.extend(reads(&b, 200, 11));
    assert_eq!(pick(&[a, b], &seqs), vec![0, 1]);
}

#[test]
fn drops_a_variant_no_read_supports() {
    let a = genome(3000, 2);
    let b = mutate(&a, 50);
    assert_eq!(pick(&[a.clone(), b], &reads(&a, 300, 0)), vec![0]);
}
