use super::file::{read, write};
use super::repeat::represented;
use super::scan::proposals;
use super::{rc, Reads, K, MAX_BRIDGES};

pub(crate) fn run(
    path: &str,
    _written: usize,
    reads: &Reads,
    max: usize,
) -> std::io::Result<usize> {
    let mut records = read(path)?;
    let max_gap = reads.max_read_len.saturating_sub(2 * K);
    if records.len() < 2 || records.len() >= max || max_gap == 0 {
        return Ok(records.len());
    }
    let observed = proposals(&records, max_gap, |contig| {
        let hits = reads.overhang_hits(contig);
        let (suffixes, ids) = reads.overhang_view(&hits);
        let suffixes: Vec<Vec<u8>> = suffixes.into_iter().map(<[u8]>::to_vec).collect();
        suffixes.into_iter().zip(ids).collect()
    });
    let mut added = 0;
    for proposal in observed {
        if added >= MAX_BRIDGES || records.len() >= max {
            break;
        }
        let mut joined = records[proposal.left].1.clone();
        joined.extend_from_slice(&proposal.gap);
        let right = &records[proposal.right].1;
        if proposal.flipped {
            joined.extend_from_slice(&rc(right));
        } else {
            joined.extend_from_slice(right);
        }
        if records.iter().any(|(_, other)| represented(&joined, other)) {
            continue;
        }
        eprintln!("IVANKA_GAP_BRIDGE {} {}", proposal.left, proposal.right);
        let name = format!(
            "ivanka_gap_bridge {} {} {}",
            proposal.left, proposal.right, proposal.support
        );
        records.push((name, joined));
        added += 1;
    }
    if added > 0 {
        write(path, &records)?;
    }
    Ok(records.len())
}
