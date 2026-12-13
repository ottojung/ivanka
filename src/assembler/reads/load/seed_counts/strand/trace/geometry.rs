//! Mate-overlap decidability for one read pair.

/// An undecided pair is dropped from seed coordinates, so this separates
/// geometry loss from cap effects.
pub(crate) fn insert(first: usize, second: usize, decided: Option<usize>) {
    eprintln!(
        "INSERTTRACE first={first} second={second} decided={} insert={}",
        decided.is_some() as u8,
        decided.unwrap_or(0)
    );
}
