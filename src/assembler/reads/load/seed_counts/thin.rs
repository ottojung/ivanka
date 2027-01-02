/// The seed floor for a sample too thin for any SOLID k-mer: about a third
/// of SOLID, since reads at 13-fold depth sample a k-mer only a few times.
pub(super) const FLOOR: u32 = 5;
/// The floor for a sample where no k-mer reaches FLOOR either.
pub(super) const LAST: u32 = 3;
