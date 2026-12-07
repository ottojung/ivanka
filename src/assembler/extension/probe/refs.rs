use super::Probe;
impl Probe<'_> {
    pub(crate) fn right_refs(&self) -> (&[&[u8]], &[u32]) {
        (&self.right_view.0, &self.right_view.1)
    }
    pub(crate) fn left_refs(&self) -> (&[&[u8]], &[u32]) {
        (&self.left_view.0, &self.left_view.1)
    }
}
