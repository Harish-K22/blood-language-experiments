fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = &v[0];
    v.push("b".to_string());
    println!("{}", w);
}
