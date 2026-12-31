use super::breakpoint;

#[test]
fn one_long_unsupported_junction_has_a_bounded_cut() {
    let core = vec![b'A'; 5500];
    let mut scanned = 0;
    let found = breakpoint::locate(&core, |_| {
        let n = scanned;
        scanned += 1;
        !(2200..2403).contains(&n)
    });
    assert_eq!(found, Some(2364));
    let mut scanned = 0;
    assert_eq!(
        breakpoint::locate(&core, |_| {
            let n = scanned;
            scanned += 1;
            !(2200..2500).contains(&n)
        }),
        None
    );
}

#[test]
fn a_core_of_exactly_two_read_windows_is_checked_and_only_seam_windows_count() {
    let span = super::support::SPAN;
    let core: Vec<u8> = (0..2 * span).map(|i| b"ACGT"[i * 7 % 4]).collect();
    assert!(super::seam::supported(&core, |_| true));
    // The window wholly inside the core's last bases does not cross the seam.
    let tail = core[core.len() - span..].to_vec();
    assert!(super::seam::supported(&core, |w| w != tail.as_slice()));
}

#[test]
fn a_closed_path_of_3524_letters_is_long_enough_to_reopen() {
    assert!(!super::support::too_short(3524));
    assert!(super::support::too_short(3523));
}
