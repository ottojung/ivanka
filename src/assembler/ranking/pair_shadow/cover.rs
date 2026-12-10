use super::{rolling_canonical_kmers, HashMap, K};

type Positions = HashMap<u64, Vec<u32>>;

// Exact containment of an oriented read in one or more sequences. A sequence
// is split at non-ACGT bytes so a read that spans an ambiguous base is never
// accepted by a k-mer prefilter alone; repeats are resolved by checking the
// recorded positions of the read's first k-mer.
pub(super) struct Cover<'a> {
    seqs: Vec<&'a [u8]>,
    parts: Vec<(&'a [u8], Positions)>,
}

impl<'a> Cover<'a> {
    pub(super) fn new(seqs: impl Iterator<Item = &'a [u8]>) -> Self {
        let mut cover = Self {
            seqs: Vec::new(),
            parts: Vec::new(),
        };
        for seq in seqs {
            cover.seqs.push(seq);
            for part in seq.split(|b| !matches!(b, b'A' | b'C' | b'G' | b'T')) {
                if part.len() < K {
                    continue;
                }
                let mut positions = Positions::new();
                for (at, kmer) in rolling_canonical_kmers(part).enumerate() {
                    positions.entry(kmer).or_default().push(at as u32);
                }
                cover.parts.push((part, positions));
            }
        }
        cover
    }

    pub(super) fn contains(&self, read: &[u8]) -> bool {
        if read.len() < K || read.iter().any(|b| !matches!(b, b'A' | b'C' | b'G' | b'T')) {
            return self.seqs.iter().any(|seq| exact(seq, read));
        }
        let kmers = rolling_canonical_kmers(read).collect::<Vec<_>>();
        self.parts.iter().any(|(seq, positions)| {
            kmers.iter().all(|k| positions.contains_key(k))
                && positions[&kmers[0]]
                    .iter()
                    .any(|&at| seq.get(at as usize..at as usize + read.len()) == Some(read))
        })
    }
}

fn exact(seq: &[u8], read: &[u8]) -> bool {
    seq.windows(read.len()).any(|window| window == read)
}
