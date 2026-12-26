use super::{encode, FastMap, Kept, ReadHits, K};

pub(super) fn dna(mut x: u64, len: usize) -> Vec<u8> {
    (0..len)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            b"ACGT"[(x & 3) as usize]
        })
        .collect()
}

/// Reads indexed as production indexes them: every twelfth window of each
/// read and its last window.
#[derive(Default)]
pub(super) struct Mock {
    seqs: Vec<Vec<u8>>,
    index: FastMap<u64, Vec<(u32, u16)>>,
}

const READ: usize = 150;

/// 150-base reads tiling each molecule from end to end, one starting every
/// `step` bases (coverage 150 / `step`, indexed depth about 13.5 / `step`
/// when `step` shares no factor with 12).
pub(super) fn reads(molecules: &[(&[u8], usize)]) -> Mock {
    let mut mock = Mock::default();
    for &(molecule, step) in molecules {
        let last = molecule.len() - READ;
        let starts = (0..last).step_by(step).chain([last]);
        for read in starts.map(|s| molecule[s..s + READ].to_vec()) {
            let id = mock.seqs.len() as u32;
            for pos in (0..READ - K).step_by(12).chain([READ - K]) {
                let key = encode(&read[pos..pos + K]).unwrap();
                mock.index.entry(key).or_default().push((id, pos as u16));
            }
            mock.seqs.push(read);
        }
    }
    mock
}

impl ReadHits for Mock {
    fn hits(&self, word: &[u8]) -> Vec<(u32, u16)> {
        let key = encode(word).unwrap();
        self.index.get(&key).cloned().unwrap_or_default()
    }

    fn read(&self, id: u32) -> &[u8] {
        &self.seqs[id as usize]
    }
}

pub(super) fn kept(contigs: &[(&[u8], usize)]) -> Kept {
    let mut kept = Kept::default();
    for &(seq, support) in contigs {
        kept.push(seq.to_vec(), support, false);
    }
    kept
}
