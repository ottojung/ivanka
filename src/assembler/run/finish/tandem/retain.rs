use super::{fasta, rolling_canonical_kmers, FastMap};

/// Drop a tandem-split piece that only repeats sequence already written, and
/// rewrite the FASTA. A kept piece joins the known set so later pieces are
/// judged against everything emitted so far, in output order.
pub(super) fn keep(out: Vec<(String, Vec<u8>, bool)>, path: &str) -> std::io::Result<usize> {
    let mut out = out;
    let mut known: FastMap<u64, ()> = FastMap::default();
    for (_, seq, _) in out.iter().filter(|record| !record.2) {
        known.extend(rolling_canonical_kmers(seq).map(|k| (k, ())));
    }
    out.retain(|(id, seq, piece)| {
        if !piece {
            return true;
        }
        let words: Vec<u64> = rolling_canonical_kmers(seq).collect();
        let shared = words.iter().filter(|k| known.contains_key(k)).count();
        if !words.is_empty() && shared * 20 >= words.len() * 19 {
            eprintln!("IVANKA_TANDEM_DROP {id} repeats another contig");
            return false;
        }
        known.extend(words.into_iter().map(|k| (k, ())));
        true
    });
    fasta::write(path, &out)
}
