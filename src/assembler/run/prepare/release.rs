use super::{Config, Reads};

// The optional audit alone needs the original seed-count map. Extension
// has completed on these reads; release stale allocations before rescue.
pub(super) fn release_completed_extension(reads: &mut Reads, audit: bool) {
    if !audit {
        // The sample's depth stays: later stages decide by it.
        let typical = reads.seed_counts.typical;
        reads.seed_counts = Default::default();
        reads.seed_counts.typical = typical;
    }
    *reads.overhang_cache.get_mut() = Default::default();
}

pub(super) fn load(config: &Config) -> std::io::Result<Reads> {
    Reads::load_for_assembly(
        &config.reads1,
        &config.reads2,
        config.max_pairs,
        config.audit.is_some(),
        true,
    )
}

/// Report the ranking stage without adding work to the assembly function.
pub(super) fn report(contigs: usize, protected: usize) {
    eprintln!(
        "Ivanka ranking {contigs} candidates by read-support density with span-favourite priority; {protected} supplied seeds protected",
    );
}
