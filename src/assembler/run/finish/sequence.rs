use super::{append_preserving_diversity, audit, Reads};

pub(super) type Extra = (Vec<Vec<u8>>, Option<Vec<u8>>);

#[allow(clippy::too_many_arguments)]
pub(super) fn select(
    contigs: Vec<Vec<u8>>,
    support: Vec<usize>,
    max: usize,
    protected: usize,
    reads: &Reads,
    (residual, rescue): Extra,
    parents: Vec<usize>,
) -> (audit::Selection, Vec<usize>) {
    let ((mut contigs, audit), lineage) =
        audit::select(contigs, support, max, protected, reads, parents);
    super::super::super::run_seed::residual::append(&mut contigs, residual, max, protected);
    if let Some(rescue) = rescue {
        // Never exceed the user-requested cap. Replace only a non-protected
        // path whose canonical 31-mers remain represented.
        append_preserving_diversity(&mut contigs, rescue, max, protected);
    }
    ((contigs, audit), lineage)
}
