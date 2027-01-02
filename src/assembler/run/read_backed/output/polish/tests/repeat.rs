//! A genome R-U-R with a terminal repeat: reads from one copy of R also
//! overlap the other copy, so an unguarded polish carries one end around
//! into the other end's sequence. Polish must stay on the genome.
use super::{haplotype, polish, rc, reads};

fn polished(repeat: usize) -> (Vec<u8>, Vec<u8>) {
    let h = haplotype(1400 + repeat);
    let (r, u) = (&h[..repeat], &h[repeat..]);
    let genome = [r, u, r].concat();
    let reads = reads(&genome, &[], 10);
    let mut entries = vec![(">a".to_string(), genome[7..genome.len() - 7].to_vec())];
    polish(&mut entries, &reads);
    (genome, entries.remove(0).1)
}

#[test]
fn polish_does_not_carry_an_end_around_a_terminal_repeat() {
    for repeat in [35, 45, 120, 300, 634, 700] {
        let (genome, out) = polished(repeat);
        assert!(
            out.len() <= genome.len(),
            "repeat {repeat}: no duplicated sequence"
        );
        let on_genome = |s: &[u8]| genome.windows(s.len()).any(|w| w == s);
        assert!(
            on_genome(&out) || on_genome(&rc(&out)),
            "repeat {repeat}: stays on the genome"
        );
    }
}
