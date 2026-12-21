//! Saturating count-min filter: collisions can only increase counts, so
//! an eligible seed can never be excluded by this prefilter.
pub(super) struct Sketch {
    first: Vec<u8>,
    second: Vec<u8>,
    floor: u8,
}
fn mix(mut x: u64) -> u64 {
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d049bb133111eb);
    x ^ (x >> 31)
}
impl Sketch {
    /// A filter for keys seen at least `floor` (at most 15) times.
    pub(super) fn new(windows: usize, floor: u32) -> Self {
        let size = (windows / 8).clamp(4096, 1 << 20).next_power_of_two();
        let floor = floor.min(15) as u8;
        Self {
            first: vec![0; size],
            second: vec![0; size],
            floor,
        }
    }
    fn positions(&self, k: u64) -> (usize, usize) {
        let mask = self.first.len() - 1;
        (
            mix(k) as usize & mask,
            mix(k ^ 0x9e3779b97f4a7c15) as usize & mask,
        )
    }
    pub(super) fn add(&mut self, k: u64) {
        let (a, b) = self.positions(k);
        self.first[a] = (self.first[a] + 1).min(15);
        self.second[b] = (self.second[b] + 1).min(15);
    }
    pub(super) fn maybe_solid(&self, k: u64) -> bool {
        let (a, b) = self.positions(k);
        self.first[a] >= self.floor && self.second[b] >= self.floor
    }
}
