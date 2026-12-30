use catalog_lib::{restock, Catalog};

fn run(c: &mut Catalog, floor: u64) -> Vec<String> {
    let mut out = Vec::new();
    for i in 0..c.names.len() {
        let label = &c.names[i];
        if c.stock[i] < floor {
            let need = floor - c.stock[i];
            restock(&mut c.stock, i, need);
        }
        out.push(format!("{label}:{}", c.stock[i]));
    }
    out
}

fn main() {
    let mut c = Catalog::empty();
    c.add("bolt".into(), 4);
    c.add("nut".into(), 12);
    for l in run(&mut c, 10) { println!("{l}"); }
}
