fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    match v.first() {
        Some(x) => { v.clear(); println!("{}", x); }
        None => {}
    }
}
