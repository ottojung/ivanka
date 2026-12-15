use super::pairs::Pair;

/// Minimum spanning pairs with enough observed bases on both sides.
pub(super) const MIN_SPAN: usize = 20;
/// Minimum one-sided-dirty spanning pairs, in either direction.
pub(super) const MIN_DIR: usize = 12;
/// Armed discordance floor: directional pairs as a percent of spanning.
pub(super) const V_PCT: usize = 25;
const MIN_SIDE: usize = 20;

/// Spanning-pair evidence at one junction: `(spanning, directional)`.
pub(super) type Profile = (usize, usize);

/// Count mapped pairs crossing `j` whose bases are clean on one side
/// (at most 10% mismatch) and dirty on the other (at least 25%).
pub(super) fn profile(seq: &[u8], j: usize, pairs: &[Pair<'_>]) -> Profile {
    let mut profile = (0usize, 0usize);
    for pair in pairs {
        if !(pair.1 < j && j < pair.3 + pair.2.len()) {
            continue;
        }
        let mut sides = [(0usize, 0usize); 2];
        for (read, off) in [(pair.0, pair.1), (pair.2, pair.3)] {
            for (i, base) in read.iter().enumerate() {
                let p = off + i;
                let side = usize::from(p >= j);
                sides[side].0 += 1;
                sides[side].1 += usize::from(*base != seq[p]);
            }
        }
        let [(lo, lm), (ro, rm)] = sides;
        if lo < MIN_SIDE || ro < MIN_SIDE {
            continue;
        }
        profile.0 += 1;
        if (lm * 10 <= lo && rm * 4 >= ro) || (rm * 10 <= ro && lm * 4 >= lo) {
            profile.1 += 1;
        }
    }
    profile
}

/// Armed cell: well-supported junctions with at least V percent of their
/// spanning pairs one-sided-dirty. Calibrated on sealed controls (REPORT).
pub(super) fn discordant(profile: &Profile) -> bool {
    profile.0 >= MIN_SPAN && profile.1 >= MIN_DIR && profile.1 * 100 >= V_PCT * profile.0
}

/// Boundaries where contiguous contained spans meet the rest of a candidate.
pub(super) fn junctions(spans: &[(usize, usize)], len: usize) -> Vec<usize> {
    let mut spans = spans.to_vec();
    spans.sort_unstable();
    let (mut out, mut end) = (Vec::new(), 0);
    for (a, b) in spans {
        if a > end {
            out.extend([end, a]);
        }
        end = end.max(b);
    }
    out.push(end);
    out.retain(|&j| j > 0 && j < len);
    out.dedup();
    out
}
