fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = &v[0];
    v = Vec::new();
    println!("{}", w);
}
