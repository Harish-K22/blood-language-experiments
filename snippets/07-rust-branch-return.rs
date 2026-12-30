fn first_or_add(v: &mut Vec<String>) -> &str {
    if let Some(f) = v.first() { return f; }
    v.push("none".to_string());
    &v[0]
}
fn main() {
    let mut v: Vec<String> = Vec::new();
    println!("{}", first_or_add(&mut v));
}
