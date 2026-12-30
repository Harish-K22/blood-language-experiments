fn pick<'a>(a: &'a str, b: &'a str, first: bool) -> &'a str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let b = String::from("right");
    let owned: String = pick(&a, &b, false).to_string();
    println!("{}", owned);
}
