use super::{
    counts::{membership_counts, single_counts},
    Index, Reads,
};

#[cfg(feature = "umi-independent-assigned-denominator-experiment")]
pub(super) fn molecule_support(component: usize, other: &Index<'_>, reads: &Reads) -> String {
    let support = super::molecule::support(other, reads);
    format!(
        "IVANKA_COMPONENT_MOLECULE_SUPPORT component={component} molecules={} identities={} max_identities={}",
        support.molecules, support.identities, support.max_identities
    )
}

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
    eprintln!("{}", molecule_support(component, &b, reads));
    #[cfg(feature = "independent-pair-prefix-experiment")]
    eprintln!("{}", super::pair_prefix::line(component, &b, reads));
    #[cfg(feature = "independent-pair-prefix-tolerant-experiment")]
    eprintln!(
        "{}",
        super::pair_prefix::tolerant::line(component, &b, reads)
    );
    counts
}
