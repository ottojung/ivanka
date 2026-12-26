use super::keep;

fn genome(n: usize, seed: u64) -> Vec<u8> {
    let mut x = seed;
    (0..n)
        .map(|_| {
            x = x
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect()
}

#[test]
fn a_mosaic_of_two_written_contigs_is_dropped() {
    let (p, shared, q) = (genome(3000, 1), genome(300, 2), genome(3000, 3));
    let (r, t) = (genome(3000, 4), genome(3000, 5));
    let a = [&p[..], &shared, &q].concat();
    let b = [&r[..], &shared, &t].concat();
    let mosaic = [&p[..], &shared, &t].concat();
    assert_eq!(keep(&[&a, &b, &mosaic]), [true, true, false]);
    // A new junction keeps it.
    let joined = [&p[..], &t].concat();
    assert_eq!(keep(&[&a, &b, &joined]), [true, true, true]);
}

#[test]
fn a_contig_inside_one_other_or_with_new_words_stays() {
    let a = genome(2000, 3);
    let mut variant = a.clone();
    variant[1000] = if a[1000] == b'A' { b'C' } else { b'A' };
    assert_eq!(keep(&[&a, &a]), [true, true]);
    assert_eq!(keep(&[&a, &variant]), [true, true]);
    assert_eq!(keep(&[&a[..1500], &a]), [true, true]);
    assert_eq!(keep(&[b"ACGT", b"ACGT"]), [true, true]);
}
