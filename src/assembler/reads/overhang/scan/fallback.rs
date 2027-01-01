use super::match_hit::Rule;
use super::{Overhang, Reads};

/// Below this many exact overlaps a contig end cannot extend (the seed
/// walks need four reads), so only then are near-exact overlaps admitted.
/// Ends that already have that support keep exactly their former reads.
const THIN_SUPPORT: usize = 4;

impl Reads {
    // Returns overhangs from reads overlapping the right end of contig. No aligner or
    // read mapper: a k-mer is only an inverted-index lookup; the overlap is compared
    // base by base, exactly unless too few exact reads reach this end of a
    // shallow sample.
    pub(crate) fn overhang_hits(&self, contig: &[u8]) -> Vec<Overhang> {
        let thin = self.seed_counts.thin();
        let rule = |tolerant, gapped| Rule {
            tolerant,
            thin,
            gapped,
        };
        let exact = self.scan_hits(contig, rule(false, false));
        // Only in a shallow sample (typical count under SHALLOW, three times the
        // solid count 15). In a deeper sample an end with few exact reads is a
        // minor strain's, and the near-exact reads there are the other strains':
        // on December 31, 2026 they joined strains in mixtures of the synthetic
        // cohorts (typical counts 51 to 175). The thin samples the fallback
        // rebuilds have typical counts up to 38, the 117 replacement cases 49 and up.
        if exact.len() >= THIN_SUPPORT
            || self.seed_counts.typical >= crate::assembler::reads::SHALLOW
        {
            return exact;
        }
        let near = self.scan_hits(contig, rule(true, false));
        // In a thin sample an end that no read reaches even so takes reads whose
        // overlap holds an inserted or missing base: at 5-fold a clonal HCV
        // contig stopped 270 bases short where the crossing reads carried them.
        // Only such an end: tried at every thin end, they led 13-fold HIV
        // contigs round the genome's repeated ends.
        if near.is_empty() && thin {
            return self.scan_hits(contig, rule(true, true));
        }
        near
    }
}
