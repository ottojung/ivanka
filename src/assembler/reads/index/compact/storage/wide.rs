use super::Hit;

/// Six aligned bytes preserve every bit of the original u32/u16 fields.
#[derive(Clone, Copy, Default)]
pub(crate) struct WideHit {
    read: [u16; 2],
    pos: u16,
}
impl From<Hit> for WideHit {
    fn from(h: Hit) -> Self {
        Self {
            read: [h.read as u16, (h.read >> 16) as u16],
            pos: h.pos,
        }
    }
}
impl From<WideHit> for Hit {
    fn from(h: WideHit) -> Self {
        Self {
            read: u32::from(h.read[0]) | (u32::from(h.read[1]) << 16),
            pos: h.pos,
        }
    }
}
