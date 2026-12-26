pub(super) fn report(seqs: &[Vec<u8>], eligible: &[bool], masks: &[u16]) {
    let placed = masks.iter().filter(|&&m| m != 0).count();
    let lens: Vec<usize> = seqs.iter().map(Vec::len).collect();
    eprintln!("IVANKA_RESIDUAL_DEBUG placed={placed} lens={lens:?} eligible={eligible:?}");
}
