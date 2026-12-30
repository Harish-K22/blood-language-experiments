fn shout(a: &str) -> &str {
    let s = a.to_uppercase();
    &s
}
fn main() { println!("{}", shout("x")); }
