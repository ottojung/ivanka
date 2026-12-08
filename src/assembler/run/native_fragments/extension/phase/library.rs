use super::fixtures::{alt, bridge, cover, empty};
use super::{rc, Reads};

pub(super) fn library(old: &[u8], tail: &[u8]) -> Reads {
    let mut data = empty();
    let left = [super::fixtures::sequence(60, 11), old.to_vec()].concat();
    let right = [tail.to_vec(), super::fixtures::sequence(60, 12)].concat();
    cover(&mut data, &left);
    cover(&mut data, &right);
    bridge(&mut data, old, tail);
    let candidate = [old, tail].concat();
    let a = candidate[..150].to_vec();
    let b = candidate[120..].to_vec();
    data.seqs.extend([a.clone(), rc(&a), b.clone(), rc(&b)]);
    for n in 0..20 {
        let mate = super::fixtures::sequence(60, 7000 + n);
        for start in [90, 120] {
            let read = candidate[start..start + 60].to_vec();
            data.seqs
                .extend([read.clone(), rc(&read), mate.clone(), rc(&mate)]);
        }
    }
    data
}

pub(super) fn mutated(seq: &[u8]) -> Vec<u8> {
    let mut out = seq.to_vec();
    for (i, b) in out.iter_mut().enumerate() {
        if i % 20 == 10 {
            *b = alt(*b);
        }
    }
    out
}
