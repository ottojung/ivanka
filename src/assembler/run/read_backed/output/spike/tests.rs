use super::{junction, Reads};

fn rc(s: &[u8]) -> Vec<u8> {
    s.iter()
        .rev()
        .map(|b| match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            _ => b'A',
        })
        .collect()
}

fn random(len: usize, seed: u64) -> Vec<u8> {
    let mut state = seed;
    (0..len)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            b"ACGT"[(state >> 11) as usize % 4]
        })
        .collect()
}

fn reads(genomes: &[(&[u8], usize)]) -> Reads {
    let mut seqs = Vec::new();
    for &(g, step) in genomes {
        let mut start = 0;
        while start + 400 <= g.len() {
            let first = g[start..start + 120].to_vec();
            let second = rc(&g[start + 280..start + 400]);
            seqs.extend([first.clone(), rc(&first), second.clone(), rc(&second)]);
            start += step;
        }
    }
    Reads {
        seqs,
        index: Default::default(),
        seed_counts: Default::default(),
        max_read_len: 120,
        overlength_rejections: Default::default(),
        overhang_cache: Default::default(),
    }
}

#[test]
fn pure_contig_is_not_split() {
    let a = random(4000, 7);
    assert_eq!(junction::find(&a, &reads(&[(&a, 15)])), None);
}
