struct P { name: String }
fn main() {
    let p = P { name: "n".to_string() };
    let r = &p.name;
    let q = p;
    println!("{} {}", r, q.name);
}
