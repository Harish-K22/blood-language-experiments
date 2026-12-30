fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    if let Some(x) = v.first() {
        v.push("b".to_string());
        println!("{}", x);
    }
}
