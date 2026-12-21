//! Simulated two-strain read pairs for contract tests.
fn strains(rng: &mut u64) -> [Vec<u8>; 2] {
    let mut next = || {
        *rng ^= *rng << 13;
        *rng ^= *rng >> 7;
        *rng ^= *rng << 17;
        *rng
    };
    let major: Vec<u8> = (0..3000).map(|_| b"ACGT"[(next() % 4) as usize]).collect();
    let mut minor = major.clone();
    for i in (20..3000).step_by(33) {
        minor[i] = b"ACGT"[(b"ACGT".iter().position(|&b| b == minor[i]).unwrap() + 1) % 4];
    }
    [major, minor]
}

pub fn fastq(pairs: &[(Vec<u8>, Vec<u8>)], mate: usize) -> Vec<u8> {
    let mut out = Vec::new();
    for (i, pair) in pairs.iter().enumerate() {
        let read = if mate == 1 { &pair.0 } else { &pair.1 };
        out.extend(format!("@p{i}/{mate}\n").bytes());
        out.extend(read);
        out.extend(b"\n+\n");
        out.extend(vec![b'I'; read.len()]);
        out.push(b'\n');
    }
    out
}

/// 60,000 pairs from two 3 kb strains 3% apart, 70/30, tagged by strain.
pub fn pairs() -> Vec<(usize, Vec<u8>, Vec<u8>)> {
    let mut rng = 0x9e37_79b9_7f4a_7c15u64;
    let genomes = strains(&mut rng);
    (0..60_000)
        .map(|i| {
            let g = usize::from(i % 10 >= 7);
            let start = (i * 7919 + i / 13) % (3000 - 300);
            let fragment = &genomes[g][start..start + 300];
            (g, fragment[..150].to_vec(), rc(fragment)[..150].to_vec())
        })
        .collect()
}

fn rc(s: &[u8]) -> Vec<u8> {
    let base = |b: u8| b"ACGT".iter().position(|&c| c == b).unwrap();
    s.iter().rev().map(|&b| b"TGCA"[base(b)]).collect()
}
