mod assembler;
#[cfg(any(test, feature = "model-report"))]
mod model;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    assembler::run()
}
