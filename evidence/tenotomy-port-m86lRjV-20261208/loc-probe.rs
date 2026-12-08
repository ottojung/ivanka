// Prints the structural lint's own code-line count for each argument.
#[path = "../../source_lints/lines.rs"]
mod lines;

fn main() {
    for path in std::env::args().skip(1) {
        let source = std::fs::read_to_string(&path).unwrap();
        println!("{:3}  {}", lines::code_lines(&source), path);
    }
}
