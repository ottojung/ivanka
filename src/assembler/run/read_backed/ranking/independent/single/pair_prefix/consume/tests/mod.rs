mod decision;
mod selection;

use super::{decide, dominated, line, Summary};

fn summary(pairs: usize, components: impl IntoIterator<Item = usize>) -> Summary {
    Summary::from_components(pairs, components.into_iter())
}
