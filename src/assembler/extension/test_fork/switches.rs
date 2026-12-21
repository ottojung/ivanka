/// Per heterozygous site along the contig: 0 when it matches h0 only, 1 when
/// it matches h1 only, None when it matches neither or both. Coordinates are
/// recovered from the seed, which the walk retains at its original offset.
fn phases(contig: &[u8], seed: &[u8], h0: &[u8], h1: &[u8]) -> Vec<Option<u8>> {
    let at = contig
        .windows(seed.len())
        .position(|w| w == seed)
        .expect("seed retained");
    let mut phases = vec![None; contig.len()];
    for (i, base) in contig.iter().enumerate() {
        let Some(coord) = i.checked_sub(at) else {
            continue;
        };
        if coord >= h0.len() || h0[coord] == h1[coord] {
            continue;
        }
        phases[i] = match base {
            b if *b == h0[coord] => Some(0),
            b if *b == h1[coord] => Some(1),
            _ => None,
        };
    }
    phases
}

/// Switches between haplotypes at heterozygous sites, how many het sites were
/// decided as the minority haplotype, and how many het sites were decided.
pub(super) fn switches(contig: &[u8], seed: &[u8], h0: &[u8], h1: &[u8]) -> (usize, usize, usize) {
    let (mut switches, mut minority, mut decided) = (0, 0, 0);
    let mut last = None;
    // Sites before the first minority call belong to the inherited prefix of
    // the primary walk, not to the branch; a branch starts at its first fork.
    for phase in phases(contig, seed, h0, h1).into_iter().flatten() {
        if last.is_none() && phase == 0 {
            continue;
        }
        if last.is_some_and(|l| l != phase) {
            switches += 1;
        }
        if phase == 1 {
            minority += 1;
        }
        decided += 1;
        last = Some(phase);
    }
    (switches, minority, decided)
}
