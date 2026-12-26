use super::{crop, unique};
#[test]
fn crops_contiguous_homologous_interval_without_cycle_jump() {
    let mut x = 12345u64;
    let p: Vec<_> = (0..3000)
        .map(|_| {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect();
    let mut q = vec![b'A'; 500];
    q.extend(&p);
    q.extend(vec![b'T'; 500]);
    assert_eq!(crop(&q, &p, p.len(), &unique(&p)), Some(p.clone()));
    assert!(crop(&q[..600], &p, p.len(), &unique(&p)).is_none());
}

#[test]
fn a_crop_may_run_on_to_the_whole_scaffold() {
    let mut x = 777u64;
    let p: Vec<_> = (0..4000)
        .map(|_| {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
            b"ACGT"[(x >> 62) as usize]
        })
        .collect();
    let mut q = vec![b'A'; 300];
    q.extend(&p);
    q.extend(vec![b'T'; 900]);
    let core = &p[..3200];
    let cropped = crop(&q, core, p.len(), &unique(core)).unwrap();
    assert_eq!(cropped.len(), p.len());
    assert_eq!(crop(&q, core, core.len(), &unique(core)).unwrap(), core);
}
