use super::{path, run};

fn revcomp(seq: &[u8]) -> Vec<u8> {
    fn complement(b: u8) -> u8 {
        match b {
            b'A' => b'T',
            b'C' => b'G',
            b'G' => b'C',
            b'T' => b'A',
            _ => b'N',
        }
    }
    seq.iter().rev().map(|&b| complement(b)).collect()
}

fn pair(read: &[u8]) -> Vec<Vec<u8>> {
    let reverse = revcomp(read);
    vec![read.to_vec(), reverse.clone(), read.to_vec(), reverse]
}

#[test]
fn junction_read_keeps_covered_protected_extension() {
    let (p, q, r, s) = (
        path(0x61, 100),
        path(0x62, 100),
        path(0x63, 100),
        path(0x64, 100),
    );
    let left = [p.as_slice(), q.as_slice(), &r[..50]].concat();
    let right = [&q[50..], r.as_slice(), s.as_slice()].concat();
    let candidate = [q.as_slice(), r.as_slice()].concat();
    let mut read = q[40..].to_vec();
    read.extend(&r[..60]);
    let reads = pair(&read);
    let kept = run(
        vec![left, right, candidate.clone()],
        vec![100, 100, 50],
        3,
        Some(&reads),
    );
    assert!(kept.iter().any(|c| c == &candidate));
}
