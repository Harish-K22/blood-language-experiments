struct Row { n: u64, name: String }
fn main() {
    let mut v = vec![Row { n: 1, name: "a".into() }, Row { n: 2, name: "b".into() }];
    let (i, j) = (std::env::args().count() - 1, 0usize);
    let a = &v[i];
    v[j] = Row { n: 0, name: "replacement".into() };
    println!("{}", a.name);
}
