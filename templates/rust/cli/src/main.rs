use clap::Parser;

/// Пример CLI-приложения на Rust.
#[derive(Parser)]
struct Args {
    /// Имя для приветствия.
    name: String,
}

fn main() {
    let args = Args::parse();
    println!("hello {}", args.name);
}
