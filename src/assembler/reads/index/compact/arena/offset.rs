pub(crate) trait Offset: Copy + Default {
    fn encode(value: usize) -> Option<Self>;
    fn value(self) -> usize;
}

impl Offset for u32 {
    fn encode(value: usize) -> Option<Self> {
        Self::try_from(value).ok()
    }

    fn value(self) -> usize {
        self as usize
    }
}

impl Offset for usize {
    fn encode(value: usize) -> Option<Self> {
        Some(value)
    }

    fn value(self) -> usize {
        self
    }
}

#[cfg(test)]
impl Offset for u8 {
    fn encode(value: usize) -> Option<Self> {
        Self::try_from(value).ok()
    }

    fn value(self) -> usize {
        usize::from(self)
    }
}
