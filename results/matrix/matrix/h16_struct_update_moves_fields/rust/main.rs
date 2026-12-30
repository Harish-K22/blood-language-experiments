struct S { a: String, b: u64 }
fn main() {
    let old = S { a: "a".to_string(), b: 1 };
    let w = &old.a;
    let new = S { b: 2, ..old };
    println!("{} {}", w, new.a);
}
