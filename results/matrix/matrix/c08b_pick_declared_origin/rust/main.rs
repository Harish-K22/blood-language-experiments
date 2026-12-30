fn pick<'a, 'b>(a: &'a str, _b: &'b str) -> &'a str { a }
fn main() {
    let a = String::from("left");
    let mut b = String::from("right");
    let r = pick(&a, &b);
    b.push('!');
    println!("{} {}", r, b);
}
