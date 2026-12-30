enum E { Some(String), None }
fn main() {
    let mut e = E::Some("a-long-string-that-lives-on-the-heap-xx".to_string());
    let n = match e { E::Some(x) => { e = E::None; x.len() } E::None => 0 };
    println!("{}", n);
}
