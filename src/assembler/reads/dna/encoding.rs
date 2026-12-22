use super::K;

const INVALID: u8 = 4;
const BASE: [u8; 256] = base_table();

const fn base_table() -> [u8; 256] {
    let mut table = [INVALID; 256];
    table[b'A' as usize] = 0;
    table[b'C' as usize] = 1;
    table[b'G' as usize] = 2;
    table[b'T' as usize] = 3;
    table
}

/// Two-bit nucleotide digit, or `INVALID` for anything but A, C, G and T.
/// The table turns the four-arm match repeated in every hot k-mer loop into
/// one bounds-check-free load.
#[inline]
pub(crate) fn base(b: u8) -> u8 {
    BASE[b as usize]
}

pub(crate) fn encode(seq: &[u8]) -> Option<u64> {
    if seq.len() != K {
        return None;
    }
    let mut n = 0u64;
    for &b in seq {
        let d = base(b);
        if d > 3 {
            return None;
        }
        n = (n << 2) | u64::from(d);
    }
    Some(n)
}

pub(crate) fn decode(mut val: u64) -> Vec<u8> {
    let mut out = vec![0; K];
    for x in out.iter_mut().rev() {
        *x = match val & 3 {
            0 => b'A',
            1 => b'C',
            2 => b'G',
            _ => b'T',
        };
        val >>= 2;
    }
    out
}
