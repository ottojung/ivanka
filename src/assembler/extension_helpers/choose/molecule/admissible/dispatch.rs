//! Select the compiled extension-admissibility rule exactly once.

/// Dispatch on the mutually exclusive experiment features. The ordinary gate
/// is the fallback, so a build without experiments is byte-for-byte unchanged.
pub(super) fn gate(placements: &mut [(u32, u64)], molecule_umis: &[String]) -> bool {
    #[cfg(feature = "umi-extension-umi-collapse-experiment")]
    {
        return super::umi_collapse::gate(placements, molecule_umis);
    }
    #[cfg(all(
        not(feature = "umi-extension-umi-collapse-experiment"),
        feature = "umi-extension-coordinate-sum-experiment"
    ))]
    {
        let _ = molecule_umis;
        return super::coordinate_sum::gate(placements);
    }
    #[cfg(all(
        not(feature = "umi-extension-umi-collapse-experiment"),
        not(feature = "umi-extension-coordinate-sum-experiment")
    ))]
    {
        let _ = molecule_umis;
        super::gate::gate(placements)
    }
}
