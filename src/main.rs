mod assembler;
mod model;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    assembler::run()
}
