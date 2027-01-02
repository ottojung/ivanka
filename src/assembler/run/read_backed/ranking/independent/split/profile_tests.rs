use super::detect::junction;
use super::fixtures::{pair, reads, sequence};
use super::profile::spans;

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

#[cfg(feature = "independent-fusion-split")]
#[test]
fn emit_rechecks_every_entry() {
    let mut fusion = sequence(7, 1200);
    fusion.extend_from_slice(&sequence(11, 1200));
    let mut pairs = Vec::new();
    for start in 100..900 {
        pairs.push(pair(&fusion, start, start + 200));
        pairs.push(pair(&fusion, 1200 + start, 1200 + start + 200));
    }
    let clean = sequence(13, 3000);
    let mut output = vec![
        (">fusion".to_string(), fusion.clone()),
        (">clean".to_string(), clean.clone()),
    ];
    super::emit(&mut output, &reads(pairs));
    assert_eq!(output.len(), 3);
    assert_eq!(output[0].1.len() + output[1].1.len(), fusion.len());
    assert_eq!(output[2], (">clean".to_string(), clean));
}
