use super::{CycleTracker, FastMap};
impl CycleTracker {
    pub(crate) fn new() -> Self {
        Self {
            seen: FastMap::default(),
            shift: 0,
            scanned: 0,
        }
    }
}
impl Default for CycleTracker {
    fn default() -> Self {
        Self::new()
    }
}
