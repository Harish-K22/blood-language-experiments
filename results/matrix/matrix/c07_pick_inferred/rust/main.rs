fn pick<'a>(a: &'a str, b: &'a str, first: bool) -> &'a str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let b = String::from("right");
    println!("{}", pick(&a, &b, false));
}
