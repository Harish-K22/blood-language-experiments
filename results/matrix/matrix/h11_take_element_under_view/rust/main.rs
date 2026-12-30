fn main() {
    let mut v: Vec<String> = vec!["a".to_string(), "b".to_string()];
    let w = &v[0];
    let taken = v.remove(0);
    println!("{} {}", w, taken);
}
