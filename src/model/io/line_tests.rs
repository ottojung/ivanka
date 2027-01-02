use super::Line;

#[test]
fn reports_agreement_and_unscored_sets() {
    let chosen = [0, 1];
    let mut line = Line {
        path: "standard",
        pairs: 10,
        candidates: 3,
        emitted: 2,
        emitted_score: -5.0,
        chosen: &chosen,
        chosen_score: f64::NEG_INFINITY,
        ms: 7,
    };
    assert!(line
        .json()
        .contains("\"emitted_score\":-5.0,\"chosen_contigs\":2,"));
    assert!(line
        .json()
        .contains("\"chosen_score\":null,\"chosen_from_emitted\":2,\"same\":true,"));
    line.emitted = 3;
    assert!(line
        .json()
        .contains("\"same\":false,\"chosen\":[0, 1],\"ms\":7}"));
}
