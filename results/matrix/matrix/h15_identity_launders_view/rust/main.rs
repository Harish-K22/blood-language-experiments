fn id(x: &String) -> &String { x }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = id(&v[0]);
    v.clear();
    println!("{}", w);
}
