fn pick<'a, 'b>(a: &'a str, b: &'b str) -> &'a str { let _ = a; b }
fn main() { println!("{}", pick("a", "b")); }
