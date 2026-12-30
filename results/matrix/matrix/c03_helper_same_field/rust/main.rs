struct Catalog { names: Vec<String>, stock: Vec<u64> }
impl Catalog {
    fn rename(&mut self, i: usize) { self.names[i] = "renamed".to_string() }
}
fn main() {
    let mut c = Catalog { names: vec!["bolt".to_string()], stock: vec![1] };
    let l = &c.names[0];
    c.rename(0);
    println!("{} {}", l, c.stock[0]);
}
