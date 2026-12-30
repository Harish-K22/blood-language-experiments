trait Wipe { fn wipe(&mut self); }
impl Wipe for Vec<String> { fn wipe(&mut self) { self.clear() } }
fn go<T: Wipe>(t: &mut T) { t.wipe() }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = &v[0];
    go(&mut v);
    println!("{}", w);
}
