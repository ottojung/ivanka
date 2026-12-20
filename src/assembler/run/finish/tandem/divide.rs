//! Choose the pieces of a detected tandem to write.
//!
//! A real tandem holds two comparable genome copies. If both pieces would be
//! kept but one is far shorter, the cut separated a genome from its terminal
//! duplication (or a wrap past the contig end), so the whole contig is kept.
use super::fasta;
use super::keep::{both_kept, keep, short, Record};
use super::{rolling_canonical_kmers, FastMap};

enum Slot {
    Plain(String, Vec<u8>),
    Split(String, Vec<u8>, super::detect::Tandem),
}

pub(super) fn split(path: &str, written: usize) -> std::io::Result<usize> {
    let mut slots: Vec<Slot> = Vec::new();
    for (id, seq) in fasta::read(path)? {
        match super::detect::find(&seq) {
            Some(t) => slots.push(Slot::Split(id, seq, t)),
            None => slots.push(Slot::Plain(id, seq)),
        }
    }
    if !slots.iter().any(|s| matches!(s, Slot::Split(..))) {
        return Ok(written);
    }
    let mut known: FastMap<u64, ()> = FastMap::default();
    for slot in &slots {
        if let Slot::Plain(_, seq) = slot {
            known.extend(rolling_canonical_kmers(seq).map(|k| (k, ())));
        }
    }
    let mut out: Vec<Record> = Vec::new();
    for slot in slots {
        let (id, seq, t) = match slot {
            Slot::Plain(id, seq) => {
                out.push((id, seq, false));
                continue;
            }
            Slot::Split(id, seq, t) => (id, seq, t),
        };
        let pieces = [
            (id.clone(), seq[..t.first_end].to_vec()),
            (id.clone() + "_tandem", seq[t.second_start..].to_vec()),
        ];
        if both_kept(&known, &pieces) && short(&pieces) {
            known.extend(rolling_canonical_kmers(&seq).map(|k| (k, ())));
            out.push((id, seq, false));
        } else {
            out.extend(keep(&mut known, pieces));
        }
    }
    fasta::write(path, &out)
}
