struct Row { n: u64, name: String }
fn main() {
    let mut v = vec![Row { n: 1, name: "a".into() }, Row { n: 2, name: "b".into() }];
    let a = &v[0];
    v[1].n = 9;
    println!("{} {}", a.name, v[1].n);
}
