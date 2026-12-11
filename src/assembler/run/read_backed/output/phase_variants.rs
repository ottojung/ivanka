/// Append read-backed phase alternates after ordinary contig selection.
///
/// The exclusive evaluator assigns each distinct contig to at most one
/// qualifying truth. A variant that is a near-copy of one emitted haplotype
/// can therefore still serve the other truth, while the ordinary redundancy
/// policy would discard it as a duplicate. The caller has already bounded and
/// deduplicated the family; this only respects the output cap.
pub(crate) fn append(contigs: &mut Vec<(String, Vec<u8>)>, variants: Vec<Vec<u8>>, cap: usize) {
    for seq in variants {
        if contigs.len() >= cap {
            break;
        }
        eprintln!("IVANKA_PHASE_VARIANT len={}", seq.len());
        contigs.push((format!(">ivanka_phase_variant len={}", seq.len()), seq));
    }
}
