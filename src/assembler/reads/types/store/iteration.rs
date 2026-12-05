use super::ReadStore;

impl ReadStore {
    pub(crate) fn iter(&self) -> impl Iterator<Item = &[u8]> + Clone {
        (0..self.len()).map(|i| &self[i])
    }

    pub(crate) fn pair(&self, i: usize) -> Option<[&[u8]; 4]> {
        let first = i.checked_mul(4)?;
        Some([
            self.get(first)?,
            self.get(first + 1)?,
            self.get(first + 2)?,
            self.get(first + 3)?,
        ])
    }

    pub(crate) fn pairs(&self) -> impl Iterator<Item = [&[u8]; 4]> {
        (0..self.len() / 4).map(|i| self.pair(i).expect("complete pair"))
    }
}

#[cfg(test)]
impl Extend<Vec<u8>> for ReadStore {
    fn extend<T: IntoIterator<Item = Vec<u8>>>(&mut self, iter: T) {
        for read in iter {
            self.push(&read);
        }
    }
}

#[cfg(test)]
impl From<Vec<Vec<u8>>> for ReadStore {
    fn from(reads: Vec<Vec<u8>>) -> Self {
        let mut result = Self::default();
        result.extend(reads);
        result
    }
}

use std::ops::Index;
impl Index<usize> for ReadStore {
    type Output = [u8];
    fn index(&self, index: usize) -> &Self::Output {
        self.get(index).expect("read ID out of range")
    }
}
