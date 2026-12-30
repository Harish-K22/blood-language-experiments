fn main() {
    let mut v: Vec<Vec<String>> = vec![vec!["a".to_string()]];
    let w = &v[0][0];
    v[0].clear();
    println!("{}", w);
}
