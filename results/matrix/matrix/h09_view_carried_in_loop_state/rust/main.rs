fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let cur = &v[0];
    for _ in 0..3 { v.push("b".to_string()); }
    println!("{}", cur);
}
