use super::Fork;

// Read overhang observations are scoped to the exact contig ends being probed.
pub(super) type View<'a> = (Vec<&'a [u8]>, Vec<u32>);
pub(crate) struct Probe<'a> {
    pub(super) right_view: View<'a>,
    pub(super) left_view: View<'a>,
    pub(crate) right: Vec<u8>,
    pub(crate) left: Vec<u8>,
    pub(crate) left_rc: Vec<u8>,
    pub(crate) right_fork: Option<Fork>,
    pub(crate) left_fork: Option<Fork>,
}

impl Probe<'_> {
    pub(crate) fn right_refs(&self) -> (&[&[u8]], &[u32]) {
        (&self.right_view.0, &self.right_view.1)
    }
    pub(crate) fn left_refs(&self) -> (&[&[u8]], &[u32]) {
        (&self.left_view.0, &self.left_view.1)
    }
}
