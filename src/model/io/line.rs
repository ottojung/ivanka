/// One report line; `chosen` indexes the emitted contigs first, then the pool.
pub(in crate::model) struct Line<'a> {
    pub(in crate::model) path: &'a str,
    pub(in crate::model) pairs: usize,
    pub(in crate::model) candidates: usize,
    pub(in crate::model) emitted: usize,
    pub(in crate::model) emitted_score: f64,
    pub(in crate::model) chosen: &'a [usize],
    pub(in crate::model) chosen_score: f64,
    pub(in crate::model) ms: u128,
}

impl Line<'_> {
    pub(in crate::model) fn json(&self) -> String {
        let num = |x: f64| x.is_finite().then(|| format!("{x:.1}"));
        let num = |x: f64| num(x).unwrap_or_else(|| "null".to_string());
        let same = self.chosen.iter().copied().eq(0..self.emitted);
        let kept = self.chosen.iter().filter(|&&i| i < self.emitted).count();
        format!(
            "{{\"path\":\"{}\",\"pairs\":{},\"candidates\":{},\"emitted\":{},\
             \"emitted_score\":{},\"chosen_contigs\":{},\"chosen_score\":{},\
             \"chosen_from_emitted\":{kept},\"same\":{same},\"chosen\":{:?},\"ms\":{}}}",
            self.path,
            self.pairs,
            self.candidates,
            self.emitted,
            num(self.emitted_score),
            self.chosen.len(),
            num(self.chosen_score),
            self.chosen,
            self.ms
        )
    }
}
