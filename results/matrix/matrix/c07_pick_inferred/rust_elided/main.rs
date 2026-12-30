fn pick(a: &str, b: &str, first: bool) -> &str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let b = String::from("right");
    println!("{}", pick(&a, &b, false));
}
