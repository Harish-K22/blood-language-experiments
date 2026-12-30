fn both(a: &mut Vec<u64>, b: &mut Vec<u64>) { a.push(1); b.push(2); }
fn main() {
    let mut v: Vec<u64> = vec![];
    both(&mut v, &mut v);
    println!("{}", v.len());
}
