fn head(v: &Vec<String>) -> Option<&String> { v.first() }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let h = head(&v);
    v.clear();
    println!("{:?}", h);
}
