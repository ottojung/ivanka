//! Reconcile a split pair whose second copy is only a repeat of written
//! sequence. Undoing such a split restores one haplotype; a pair that is a
//! genuine tandem duplication stays split. Reference-blind: only Ivanka's
//! own contigs and k-mers are used.
use super::{rolling_canonical_kmers, FastMap};

/// A piece repeats the written contigs at this share of its k-mers (95%).
const REPEAT: (usize, usize) = (19, 20);

fn repeated(seq: &[u8], known: &FastMap<u64, ()>) -> bool {
    let words: Vec<u64> = rolling_canonical_kmers(seq).collect();
    let shared = words.iter().filter(|k| known.contains_key(k)).count();
    !words.is_empty() && shared * REPEAT.1 >= words.len() * REPEAT.0
}

fn remember(seq: &[u8], known: &mut FastMap<u64, ()>) {
    known.extend(rolling_canonical_kmers(seq).map(|k| (k, ())));
}

fn repeats_of(seq: &[u8], other: &[u8]) -> bool {
    let mut known: FastMap<u64, ()> = FastMap::default();
    remember(other, &mut known);
    repeated(seq, &known)
}

/// Decide each split pair together, in output order. `pairs` holds
/// (first index, second index, overlap of the two pieces). A pair whose
/// first piece stands and whose second piece only repeats written sequence,
/// but is not itself a repeat of the first piece, is one haplotype cut at a
/// shared repeat: restore the joined original. Every other pair keeps the
/// ordinary keep-or-drop rule.
pub(super) fn reconcile(out: &mut Vec<(String, Vec<u8>, bool)>, pairs: &[(usize, usize, usize)]) {
    let mut known: FastMap<u64, ()> = FastMap::default();
    for (_, seq, _) in out.iter().filter(|r| !r.2) {
        remember(seq, &mut known);
    }
    let mut gone = vec![false; out.len()];
    for &(first, second, overlap) in pairs {
        let first_repeats = repeated(&out[first].1, &known);
        if !first_repeats {
            remember(&out[first].1, &mut known);
        }
        let second_repeats = repeated(&out[second].1, &known);
        let second_is_first = repeats_of(&out[second].1, &out[first].1);
        if !first_repeats && second_repeats && !second_is_first {
            let mut joined = out[first].1.clone();
            joined.extend_from_slice(&out[second].1[overlap..]);
            eprintln!("IVANKA_TANDEM_JOIN {} {}", out[first].0, joined.len());
            out[first].1 = joined;
            remember(&out[first].1, &mut known);
            gone[second] = true;
            continue;
        }
        if !second_repeats {
            remember(&out[second].1, &mut known);
        }
        for (i, repeats) in [(first, first_repeats), (second, second_repeats)] {
            if repeats {
                eprintln!("IVANKA_TANDEM_DROP {} repeats another contig", out[i].0);
            }
            gone[i] = repeats;
        }
    }
    let mut gone = gone.into_iter();
    out.retain(|_| !gone.next().unwrap_or(false));
}
