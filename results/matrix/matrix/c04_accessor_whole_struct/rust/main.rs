struct Catalog { names: Vec<String>, stock: Vec<u64> }
impl Catalog {
    fn label(&self, i: usize) -> &str { &self.names[i] }
}
fn main() {
    let mut c = Catalog { names: vec!["bolt".to_string()], stock: vec![1] };
    let l = c.label(0);
    c.stock[0] += 10;
    println!("{} {}", l, c.stock[0]);
}
