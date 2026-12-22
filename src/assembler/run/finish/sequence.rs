#[cfg(feature = "closed-cycle-linearization-experiment")]
use super::tandem::{read, write};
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
) -> audit::Selection {
    let (mut contigs, audit) = audit::select(contigs, support, max, protected, reads);
    super::super::super::run_seed::residual::append(&mut contigs, residual, max, protected);
    if let Some(rescue) = rescue {
        // Never exceed the user-requested cap. Replace only a non-protected
        // path whose canonical 31-mers remain represented.
        append_preserving_diversity(&mut contigs, rescue, max, protected);
    }
    (contigs, audit)
}
#[cfg(feature = "closed-cycle-linearization-experiment")]
pub(super) fn rotate(
    path: &str,
    reads: &Reads,
    linearize: fn(&[u8], &Reads) -> Option<Vec<u8>>,
) -> std::io::Result<()> {
    let records = read(path)?;
    let mut out = Vec::with_capacity(records.len());
    let mut changed = false;
    for (id, seq) in records {
        match linearize(&seq, reads) {
            Some(linear) => {
                eprintln!(
                    "IVANKA_CLOSED_CYCLE_LINEARIZED {id} before={} after={}",
                    seq.len(),
                    linear.len()
                );
                out.push((id, linear, false));
                changed = true;
            }
            None => out.push((id, seq, false)),
        }
    }
    if changed {
        write(path, &out)?;
    }
    Ok(())
}
