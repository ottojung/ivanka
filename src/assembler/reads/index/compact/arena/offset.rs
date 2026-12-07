pub(crate) trait Offset: Copy + Default {
    const MAX: usize;
    fn encode(value: usize) -> Option<Self>;
    fn value(self) -> usize;
}

impl Offset for u32 {
    const MAX: usize = u32::MAX as usize;

    fn encode(value: usize) -> Option<Self> {
        Self::try_from(value).ok()
    }

    fn value(self) -> usize {
        self as usize
    }
}

impl Offset for usize {
    const MAX: usize = usize::MAX;

    fn encode(value: usize) -> Option<Self> {
        Some(value)
    }

    fn value(self) -> usize {
        self
    }
}

#[cfg(test)]
impl Offset for u8 {
    const MAX: usize = u8::MAX as usize;

    fn encode(value: usize) -> Option<Self> {
        Self::try_from(value).ok()
    }

    fn value(self) -> usize {
        usize::from(self)
    }
}
