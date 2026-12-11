use super::detect::junction;
use super::fixtures::{pair, reads, sequence};
use super::profile::{read_width, spans};

#[test]
fn read_spans_distinguish_fusion_from_one_genome() {
    let mut fusion = sequence(7, 1200);
    fusion.extend_from_slice(&sequence(11, 1200));
    let mut split_pairs = Vec::new();
    for start in (100..900).step_by(30) {
        split_pairs.push(pair(&fusion, start, start + 200));
        split_pairs.push(pair(&fusion, 1200 + start, 1200 + start + 200));
    }
    for _ in 0..5 {
        let more = split_pairs.clone();
        split_pairs.extend(more);
    }
    let split = reads(split_pairs);
    assert_eq!(read_width(&split), split.seqs[0].len());
    assert!(junction(&spans(&fusion, &split), fusion.len()).is_some());
    let mut whole_pairs = (0..2100)
        .step_by(20)
        .map(|start| pair(&fusion, start, start + 200))
        .collect::<Vec<_>>();
    for _ in 0..4 {
        let more = whole_pairs.clone();
        whole_pairs.extend(more);
    }
    let whole = reads(whole_pairs);
    assert_eq!(junction(&spans(&fusion, &whole), fusion.len()), None);
}
