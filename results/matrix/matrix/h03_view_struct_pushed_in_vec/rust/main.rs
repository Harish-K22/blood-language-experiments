struct Hold<'a> { t: &'a str }
fn main() {
    let mut s = String::from("a-long-string-that-lives-on-the-heap-xx");
    let mut hs: Vec<Hold> = Vec::new();
    hs.push(Hold { t: &s });
    s.push_str("more");
    println!("{}", hs[0].t.len());
}
