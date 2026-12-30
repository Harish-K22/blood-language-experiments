struct Catalog { names: Vec<String>, stock: Vec<u64> }
impl Catalog {
    fn restock(&mut self, i: usize, n: u64) { self.stock[i] += n }
}
fn label(names: &Vec<String>, i: usize) -> &str { &names[i] }
fn main() {
    let mut c = Catalog { names: vec!["bolt".to_string()], stock: vec![1] };
    let l = label(&c.names, 0);
    c.restock(0, 10);
    println!("{} {}", l, c.stock[0]);
}
