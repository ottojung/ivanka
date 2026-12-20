use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};

/// A fast hasher for maps keyed by two-bit k-mer codes or read positions.
/// Only lookups use it: no output depends on any map's iteration order, so
/// changing the hasher cannot change an assembly. Inputs are local data, so
/// resistance to adversarial keys is not needed.
#[derive(Default, Clone, Copy)]
pub(crate) struct KmerHasher(u64);

impl Hasher for KmerHasher {
    fn finish(&self) -> u64 {
        self.0
    }
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.0 = mix(self.0 ^ u64::from(b));
        }
    }
    fn write_u64(&mut self, x: u64) {
        self.0 = mix(self.0 ^ x);
    }
    fn write_u32(&mut self, x: u32) {
        self.write_u64(u64::from(x));
    }
    fn write_usize(&mut self, x: usize) {
        self.write_u64(x as u64);
    }
}

/// The SplitMix64 finalizer: every input bit affects every output bit.
fn mix(mut z: u64) -> u64 {
    z = z.wrapping_add(0x9e37_79b9_7f4a_7c15);
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    z ^ (z >> 31)
}

pub(crate) type FastMap<K, V> = HashMap<K, V, BuildHasherDefault<KmerHasher>>;
