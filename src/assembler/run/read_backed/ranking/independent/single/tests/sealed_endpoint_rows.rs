use super::pair_prefix::Support;

pub(super) struct Row {
    pub(super) kind: &'static str,
    pub(super) seed: u32,
    pub(super) category: &'static str,
    pub(super) pairs: usize,
    pub(super) distinct: usize,
    pub(super) max: usize,
    pub(super) dup5: f64,
    pub(super) amplified: bool,
}

pub(super) fn call(row: &Row) -> bool {
    Support {
        pairs: row.pairs,
        max_multiplicity: row.max,
        ..Support::default()
    }
    .amplified()
}

pub(super) fn rows() -> impl Iterator<Item = Row> {
    include_str!("sealed_v28_endpoint_rows.tsv")
        .lines()
        .filter(|line| !line.starts_with('#') && !line.is_empty())
        .map(|line| {
            let field: Vec<&str> = line.split('\t').collect();
            Row {
                kind: field[0],
                seed: field[1].parse().unwrap(),
                category: field[4],
                pairs: field[5].parse().unwrap(),
                distinct: field[6].parse().unwrap(),
                max: field[7].parse().unwrap(),
                dup5: field[8].parse().unwrap(),
                amplified: field[9] == "true",
            }
        })
}

#[test]
fn every_sealed_row_keeps_its_endpoint_call() {
    let rows: Vec<Row> = rows().collect();
    assert_eq!(rows.len(), 17);
    for row in &rows {
        assert_eq!(call(row), row.amplified, "seed {} {}", row.seed, row.kind);
        assert!(row.max <= row.pairs && row.distinct <= row.pairs);
        assert!((0.0..=1.0).contains(&row.dup5));
    }
}
