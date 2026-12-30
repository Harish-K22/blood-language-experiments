#[cfg(variant = "split")]
fn report(c: &mut Catalog, floor: u64) -> Vec<String> {
    let mut out = Vec::new();
    for i in 0..c.names.len() {
        let label = &c.names[i];
        if c.stock[i] < floor {
            let need = floor - c.stock[i];
            columns::restock(&mut c.stock, i, need);
            columns::note(&mut c.audit, format!("restocked {label}"));
        }
        out.push(format!("{label}:{}", c.stock[i]));
    }
    out
}
