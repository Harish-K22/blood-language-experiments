fn main() {
    let mut a: Vec<String> = vec!["a".to_string()];
    let mut b: Vec<String> = vec![];
    let w = &a[0];
    std::mem::swap(&mut a, &mut b);
    println!("{}", w);
}
