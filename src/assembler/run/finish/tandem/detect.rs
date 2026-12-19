use super::FastMap;

/// Short exact words are enough to see two homologous strains side by side.
const WORD: usize = 15;
/// Closer copies are an ordinary repeat inside one genome.
const MIN_OFFSET: u32 = 2000;
/// Offsets are grouped in bands so that small indels stay in one copy.
const BAND: u32 = 100;
/// A word seen more often is a low-complexity repeat, not a copy marker.
const MAX_OCCURRENCES: usize = 4;
const MIN_HITS: usize = 300;
/// Far longer than any genuine repeat of the viral genomes in scope (an HIV
/// LTR is about 630 nt).
const MIN_SPAN: u32 = 1500;

/// Where a contig that holds two homologous copies in tandem divides: the
/// first copy ends at `first_end`, the second starts at `second_start`.
pub(super) struct Tandem {
    pub(super) first_end: usize,
    pub(super) second_start: usize,
}

fn code(word: &[u8]) -> Option<u32> {
    word.iter().try_fold(0u32, |acc, &b| {
        let d = match b {
            b'A' => 0,
            b'C' => 1,
            b'G' => 2,
            b'T' => 3,
            _ => return None,
        };
        Some((acc << 2) | d)
    })
}

pub(super) fn find(seq: &[u8]) -> Option<Tandem> {
    let mut at: FastMap<u32, Vec<u32>> = FastMap::default();
    for (i, word) in seq.windows(WORD).enumerate() {
        if let Some(c) = code(word) {
            at.entry(c).or_default().push(i as u32);
        }
    }
    let bands = super::band::pairs(at.values(), MAX_OCCURRENCES, MIN_OFFSET, BAND);
    let (q_first, q_last, p_first) = super::band::best(&bands, MIN_HITS)?;
    (q_last - q_first >= MIN_SPAN).then_some(Tandem {
        first_end: (q_last as usize + WORD).max(p_first as usize),
        second_start: p_first as usize,
    })
}
