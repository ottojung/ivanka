use super::{additive, extension, recycle, represent, support, Reads};
use std::collections::HashSet;
use std::io;

/// Fill unused native contig slots with intact read-derived fragments.
/// The baseline allocation is unchanged; a later additive pass may use only
/// slots it leaves free. Non-seed contigs can then be extended by an
/// intact observation containing their entire previous sequence.
pub(crate) fn retain(
    contigs: &mut Vec<Vec<u8>>,
    reads: &Reads,
    limit: usize,
    supplied: Option<&str>,
    protected: usize,
    mas: bool,
) -> io::Result<usize> {
    if contigs.len() >= limit {
        return Ok(0);
    }
    let mut represented = HashSet::new();
    represent::covered(&mut represented, contigs, supplied)?;
    let first = protected.min(contigs.len());
    let mut added = 0;
    let candidates = support::ranked(reads);
    for (seq, observed_pairs) in &candidates {
        if contigs.len() >= limit {
            break;
        }
        if !represent::uncovered(&represented, seq) {
            continue;
        }
        // Direct additions are downstream consumers too: skip any fragment
        // whose junction to a contained contig is phase-discordant.
        if extension::phase::retain(contigs, &[(seq.clone(), *observed_pairs)], reads).is_empty() {
            continue;
        }
        support::claim(&mut represented, contigs, seq, *observed_pairs);
        added += 1;
    }
    added += additive::fill(contigs, &mut represented, &candidates, limit, reads);
    let tail = &mut contigs[first..];
    extension::verified(tail, &mut represented, &candidates, reads, mas);
    recycle::verified(
        contigs,
        &mut represented,
        &candidates,
        first,
        limit,
        reads,
        mas,
    );
    eprintln!("IVANKA_NATIVE_FRAGMENT_TOTAL added={added} limit={limit}");
    Ok(added)
}
