use std::collections::HashMap;
fn main() {
    let mut m: HashMap<String, String> = HashMap::new();
    m.insert("k".into(), "v".into());
    let r = m.get("k");
    m.insert("z".into(), "q".into());
    println!("{:?}", r);
}
