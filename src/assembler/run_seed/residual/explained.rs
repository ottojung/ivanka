use super::rc;

/// Exact containment test against the contigs emitted so far.
pub(super) struct Filter<'a> {
    contigs: &'a [Vec<u8>],
}

impl<'a> Filter<'a> {
    pub(super) fn new(contigs: &'a [Vec<u8>]) -> Self {
        Self { contigs }
    }

    /// A mate is explained when it, or its reverse complement, occurs
    /// verbatim in some contig; no approximate match is accepted.
    pub(super) fn contains(&self, read: &[u8]) -> bool {
        if read.is_empty() {
            return false;
        }
        let reverse = rc(read);
        self.contigs
            .iter()
            .any(|c| contains(c, read) || contains(c, &reverse))
    }
}

fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    haystack.len() >= needle.len() && haystack.windows(needle.len()).any(|w| w == needle)
}
