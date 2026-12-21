//! Output-locking tests (Intent 027, milestone 1): the assembler's exact
//! output on a broad generated corpus. Any semantic change to the output
//! fails this test; see README.md.
mod corpus;
mod manifest;
mod plan;
mod runs;
mod sha256;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Mutex;

// The lock is release-build output, the build MiCall runs. A debug build is
// about five times slower, so CI runs this test with --release.
#[test]
#[cfg_attr(
    debug_assertions,
    ignore = "release only: cargo test --release --test output_lock"
)]
fn assembler_output_matches_the_lock() {
    let corpus = corpus::generate();
    let cases = corpus::cases(&corpus);
    let plain: Vec<String> = corpus
        .inputs
        .iter()
        .filter(|l| l.split('\t').nth(2) == Some("R1.fastq"))
        .map(|l| l.split('\t').nth(1).unwrap().to_owned())
        .collect();
    let plan = plan::plan(&cases, &plain);
    let out = std::path::Path::new(env!("CARGO_TARGET_TMPDIR")).join("output-lock-actual");
    let _ = std::fs::remove_dir_all(&out);
    std::fs::create_dir_all(&out).unwrap();
    let next = AtomicUsize::new(0);
    let lines: Vec<Mutex<String>> = plan.iter().map(|_| Mutex::new(String::new())).collect();
    let workers = std::thread::available_parallelism().map_or(4, |n| n.get());
    std::thread::scope(|scope| {
        for _ in 0..workers {
            scope.spawn(|| loop {
                let i = next.fetch_add(1, Ordering::Relaxed);
                let Some((case, variant)) = plan.get(i) else {
                    break;
                };
                *lines[i].lock().unwrap() = runs::run(&corpus.dir, case, variant, &out);
            });
        }
    });
    let mut actual = corpus.inputs.clone();
    actual.extend(lines.into_iter().map(|l| l.into_inner().unwrap()));
    manifest::check(&actual, &out);
}
