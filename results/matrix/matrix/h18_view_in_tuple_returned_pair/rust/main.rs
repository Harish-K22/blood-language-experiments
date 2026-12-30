fn pair(v: &Vec<String>) -> (&String, usize) { (&v[0], v.len()) }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let p = pair(&v);
    v.push("b".to_string());
    println!("{} {}", p.0, p.1);
}
