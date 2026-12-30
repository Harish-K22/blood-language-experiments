fn ra(v: &mut Vec<String>, n: u64) -> usize {
    let w = &v[0];
    if n > 0 { rb(v, n - 1); }
    w.len()
}
fn rb(v: &mut Vec<String>, n: u64) -> usize { v.clear(); v.push("x".to_string()); ra(v, n) }
fn main() { let mut v = vec!["abc".to_string()]; println!("{}", ra(&mut v, 1)); }
