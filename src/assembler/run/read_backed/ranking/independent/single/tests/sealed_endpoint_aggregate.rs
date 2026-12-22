use super::sealed_endpoint_rows::{call, rows};

#[test]
fn vector_is_pinned_to_the_sealed_verdict() {
    assert!(include_str!("sealed_v28_endpoint_rows.tsv")
        .contains("dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93"));
}

fn fraction(kind: &str) -> f64 {
    let subset: Vec<_> = rows().filter(|row| row.kind == kind).collect();
    assert!(!subset.is_empty());
    subset.iter().filter(|row| call(row)).count() as f64 / subset.len() as f64
}

fn decision(f: f64, z: f64) -> &'static str {
    if z == 1.0 && f == 0.0 {
        "ENDPOINT-SEPARATES"
    } else if z - f >= 0.5 {
        "ENDPOINT-PARTIAL"
    } else if z - f <= 0.0 {
        "ENDPOINT-NOT-SEPARATES"
    } else {
        "ENDPOINT-MIXED"
    }
}

#[test]
fn sealed_aggregate_is_endpoint_separates() {
    let (f, z) = (fraction("F"), fraction("Z"));
    assert_eq!((f, z), (0.0, 1.0));
    assert_eq!(z - f, 1.0);
    assert_eq!(decision(f, z), "ENDPOINT-SEPARATES");
}

#[test]
fn repair_subset_is_all_amplified() {
    let repair: Vec<_> = rows()
        .filter(|row| row.kind == "Z" && row.category == "INDEPENDENT")
        .collect();
    assert_eq!(repair.len(), 5);
    assert!(repair.iter().all(call));
}
