use super::{encode, rc, FastMap, K};

#[cfg(any(feature = "residual-approx-explained", test))]
mod approx;

/// Exact containment test against the contigs emitted so far.
pub(super) struct Filter<'a> {
    contigs: &'a [Vec<u8>],
    /// Every forward 31-mer start of every contig: a contained read must
    /// begin at one of the positions of its own first 31-mer.
    starts: FastMap<u64, Vec<(u32, u32)>>,
}

impl<'a> Filter<'a> {
    pub(super) fn new(contigs: &'a [Vec<u8>]) -> Self {
        let mut starts: FastMap<u64, Vec<(u32, u32)>> = FastMap::default();
        for (c, seq) in contigs.iter().enumerate() {
            for (p, window) in seq.windows(K).enumerate() {
                if let Some(code) = encode(window) {
                    starts.entry(code).or_default().push((c as u32, p as u32));
                }
            }
        }
        Self { contigs, starts }
    }

    /// A mate is explained when it, or its reverse complement, occurs
    /// verbatim in some contig; no approximate match is accepted. The
    /// `residual-approx-explained` experiment relaxes this to the bounded
    /// mismatch test in `approx`.
    pub(super) fn contains(&self, read: &[u8]) -> bool {
        if read.is_empty() {
            return false;
        }
        let reverse = rc(read);
        self.forward(read) || self.forward(&reverse)
    }

    #[cfg(feature = "residual-approx-explained")]
    fn forward(&self, needle: &[u8]) -> bool {
        self.approx(needle)
    }

    #[cfg(not(feature = "residual-approx-explained"))]
    fn forward(&self, needle: &[u8]) -> bool {
        self.occurs(needle)
    }

    /// Same answer as scanning every contig window: only positions whose
    /// 31-mer equals the needle's first 31-mer can hold the needle.
    fn occurs(&self, needle: &[u8]) -> bool {
        let Some(code) = needle.get(..K).and_then(encode) else {
            return self.contigs.iter().any(|c| contains(c, needle));
        };
        self.starts.get(&code).is_some_and(|starts| {
            starts
                .iter()
                .any(|&(c, p)| self.contigs[c as usize][p as usize..].starts_with(needle))
        })
    }
}

fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    haystack.len() >= needle.len() && haystack.windows(needle.len()).any(|w| w == needle)
}
