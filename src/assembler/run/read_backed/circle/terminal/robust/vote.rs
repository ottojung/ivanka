use super::CHUNK;
use std::collections::HashMap;

// A single complete observed extension must have at least five independent
// votes and 95% agreement of full votes. Short observations also must agree
// at 95%; a conflict within one pair is counted as disagreement.
pub(super) fn choose<'a>(
    values: impl Iterator<Item = Option<&'a [u8]>> + Clone,
) -> Option<[u8; CHUNK]> {
    let mut counts = HashMap::new();
    let mut complete = 0usize;
    for value in values.clone() {
        match value {
            Some(v) if v.len() == CHUNK => {
                complete += 1;
                *counts.entry(v).or_insert(0usize) += 1;
            }
            None => complete += 1,
            _ => {}
        }
    }
    let (chunk, count) = counts.into_iter().max_by_key(|(_, n)| *n)?;
    if count < 5 || count * 100 < complete * 95 {
        return None;
    }
    let (mut total, mut agree) = (0usize, 0usize);
    for v in values {
        total += 1;
        agree += usize::from(v.is_some_and(|v| chunk.starts_with(v)));
    }
    (agree * 100 >= total * 95)
        .then(|| chunk.try_into().ok())
        .flatten()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn full_observation_is_required_and_conflicts_are_counted() {
        let good = b"ACGTACGTACGTACGT".as_slice();
        let bad = b"TCGTACGTACGTACGT".as_slice();
        let mut votes = vec![Some(good); 19];
        votes.push(Some(bad));
        assert_eq!(choose(votes.iter().copied()).unwrap().as_slice(), good);
        votes.push(None);
        assert!(choose(votes.iter().copied()).is_none());
        assert!(choose([Some(&good[..8]); 20].into_iter()).is_none());
    }
}
