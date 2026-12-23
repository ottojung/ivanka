use super::paths::Candidate;
use super::Entry;

/// Emit the chosen original and residual-graph component. Index 0 is the
/// existing output, so it is preserved byte for byte with its header.
pub(super) fn chosen(
    output: &mut Vec<Entry>,
    seqs: &[Vec<u8>],
    candidates: &[Candidate],
    a: usize,
    b: usize,
) {
    let mut all: Vec<&[u8]> = seqs.iter().map(Vec::as_slice).collect();
    all.extend(candidates.iter().map(|c| c.seq.as_slice()));
    let primary = if a == 0 {
        output[0].clone()
    } else {
        (
            format!(">ivanka_residual_primary_{} len={}", a, all[a].len()),
            all[a].to_vec(),
        )
    };
    let secondary = (
        format!(">ivanka_residual_graph len={}", all[b].len()),
        all[b].to_vec(),
    );
    eprintln!("IVANKA_RESIDUAL_GRAPH components={a},{b}");
    *output = vec![primary, secondary];
}
