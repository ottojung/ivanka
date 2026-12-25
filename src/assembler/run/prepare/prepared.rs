/// The selected candidates still carry their original per-read extension
/// support; the protected prefix is kept separate from discovered contigs.
pub(in crate::assembler::run) struct Prepared {
    pub(in crate::assembler::run) reads: super::Reads,
    pub(in crate::assembler::run) contigs: Vec<Vec<u8>>,
    pub(in crate::assembler::run) support: Vec<usize>,
    pub(in crate::assembler::run) protected: usize,
    pub(in crate::assembler::run) rescue: Option<Vec<u8>>,
    pub(in crate::assembler::run) phase_variants: Vec<Vec<u8>>,
    pub(in crate::assembler::run) late_phase_variants: Vec<(Vec<u8>, usize)>,
    pub(in crate::assembler::run) mas: bool,
}
