fn pick<'a>(a: &'a str, b: &'a str, first: bool) -> &'a str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let mut b = String::from("right");
    let r = pick(&a, &b, true);
    b.push('!');
    println!("{}", r);
}
