use super::{
    counts::{membership_counts, single_counts},
    Index, Reads,
};

pub(super) fn classify(
    primary: &[u8],
    other: &[u8],
    reads: &Reads,
    total: usize,
    placed: usize,
    exact: usize,
    component: usize,
) -> [usize; 4] {
    let (a, b) = (Index::new(primary), Index::new(other));
    let counts = if placed * 3 >= total * 2 {
        let counts = single_counts(&a, &b, reads);
        eprintln!(
            "IVANKA_SINGLE_MATE component={component} complete={exact}/{placed} single={counts:?}"
        );
        counts
    } else {
        let counts = membership_counts(&a, &b, reads);
        eprintln!("IVANKA_COMPONENT_MEMBERSHIP component={component} complete={exact}/{placed} member={counts:?}");
        counts
    };
    #[cfg(feature = "umi-independent-assigned-denominator-experiment")]
    {
        let support = super::molecule::support(&b, reads);
        eprintln!(
            "IVANKA_COMPONENT_MOLECULE_SUPPORT component={component} molecules={} identities={} max_identities={}",
            support.molecules, support.identities, support.max_identities
        );
    }
    counts
}
