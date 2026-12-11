/// Read-backed evidence per candidate contig.
pub(crate) struct Statistics {
    pub(crate) depth: Vec<Vec<u32>>,
    pub(crate) pairs: Vec<usize>,
    pub(crate) coverage: Vec<usize>,
}

impl Statistics {
    pub(crate) fn new(depth: Vec<Vec<u32>>, pairs: Vec<usize>) -> Self {
        let coverage = coverage(&depth);
        Self {
            depth,
            pairs,
            coverage,
        }
    }

    /// Recompute covered breadth after molecule promotion.
    #[cfg(feature = "umi-molecule-experiment")]
    pub(crate) fn refresh_coverage(&mut self) {
        self.coverage = coverage(&self.depth);
    }
}

fn coverage(depth: &[Vec<u32>]) -> Vec<usize> {
    depth
        .iter()
        .map(|d| d.iter().filter(|&&v| v >= 3).count())
        .collect()
}
