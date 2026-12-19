/// The four bases in two-bit code order.
pub(super) const BASES: [u8; 4] = [b'A', b'C', b'G', b'T'];

pub(super) fn code(base: u8) -> Option<usize> {
    match base {
        b'A' => Some(0),
        b'C' => Some(1),
        b'G' => Some(2),
        b'T' => Some(3),
        _ => None,
    }
}
