fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    for x in &v {
        v = Vec::new();
        println!("{}", x);
    }
}
