#[cfg(variant = "clone")]
fn report(c: &mut Catalog, floor: u64) -> Vec<String> {
    let mut out = Vec::new();
    for i in 0..c.names.len() {
        let label = c.names[i].clone();
        if c.stock[i] < floor {
            c.restock(i, floor - c.stock[i]);
            c.note(format!("restocked {label}"));
        }
        out.push(format!("{label}:{}", c.stock[i]));
    }
    out
}
