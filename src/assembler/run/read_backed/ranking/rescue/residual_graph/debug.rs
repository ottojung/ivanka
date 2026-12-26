use super::support;

pub(super) fn report(seqs: &[Vec<u8>], eligible: &[bool], masks: &[u16]) {
    let placed = masks.iter().filter(|&&m| m != 0).count();
    let hist = support::histogram(masks);
    let lens: Vec<usize> = seqs.iter().map(Vec::len).collect();
    eprintln!("IVANKA_RESIDUAL_DEBUG placed={placed} lens={lens:?} eligible={eligible:?}");
    for i in 1..seqs.len() {
        let f = support::fit(&hist, 0, i);
        eprintln!("IVANKA_RESIDUAL_DEBUG alt={i} union={} novel={} lost={}", f.union, f.novel, f.lost);
    }
}
