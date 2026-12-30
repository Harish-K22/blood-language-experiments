pub struct Catalog {
    pub names: Vec<String>,
    pub stock: Vec<u64>,
    pub audit: Vec<String>,
}

impl Catalog {
    pub fn empty() -> Catalog { Catalog { names: vec![], stock: vec![], audit: vec![] } }
    pub fn add(&mut self, name: String, qty: u64) {
        self.names.push(name);
        self.stock.push(qty);
    }
}

/// Raises item `i` by `n`. The column it may change is in the signature.
pub fn restock(stock: &mut [u64], i: usize, n: u64) {
    stock[i] += n;
}

/// The whole-struct style: the borrow checker must assume it can touch everything.
impl Catalog {
    pub fn restock_all_fields(&mut self, i: usize, n: u64) {
        self.stock[i] += n;
    }
}
