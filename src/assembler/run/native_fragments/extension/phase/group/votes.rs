/// Dense vote tables for one group: a generation-stamped counter per
/// `(contig, mate, orientation, offset)`, so a hit is an array update instead
/// of a hash insertion. Counts and winners are identical to a hash histogram.
pub(super) struct Votes {
    pub(super) width: usize,
    pub(super) bias: usize,
    pub(super) stamps: Vec<u32>,
    // A read contributes at most one vote per slot and is at most u16::MAX
    // bases, so a count stays below 65536.
    pub(super) counts: Vec<u16>,
    pub(super) touched: Vec<u64>,
    generation: u32,
}

impl Votes {
    pub(super) fn new(seqs: &[&[u8]], max_read: usize) -> Self {
        let width = seqs.iter().map(|s| s.len()).max().unwrap_or(0) + max_read + 2;
        let slots = seqs.len() * 4 * width;
        Self {
            width,
            bias: max_read,
            stamps: vec![0; slots],
            counts: vec![0; slots],
            touched: Vec::new(),
            generation: 0,
        }
    }

    /// Start one read: every slot touched before is stale by generation.
    pub(super) fn begin(&mut self) {
        self.generation = self.generation.wrapping_add(1);
        if self.generation == 0 {
            self.stamps.fill(0);
            self.generation = 1;
        }
        self.touched.clear();
    }

    pub(super) fn add(&mut self, sid: usize, mate: usize, forward: bool, off: i64) {
        let array = sid * 4 + mate * 2 + usize::from(forward);
        let within = (off + self.bias as i64) as usize;
        let idx = array * self.width + within;
        if self.stamps[idx] != self.generation {
            self.stamps[idx] = self.generation;
            self.counts[idx] = 0;
            self.touched.push(((array as u64) << 32) | within as u64);
        }
        self.counts[idx] += 1;
    }
}
