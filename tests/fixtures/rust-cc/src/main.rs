extern "C" {
    fn p94_hello() -> i32;
}

fn main() {
    println!("hello {}", unsafe { p94_hello() });
}
