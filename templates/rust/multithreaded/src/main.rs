use std::thread;

fn main() {
    let handles: Vec<_> = (0..4).map(|i| thread::spawn(move || i * i)).collect();
    for handle in handles {
        println!("{}", handle.join().unwrap());
    }
}
