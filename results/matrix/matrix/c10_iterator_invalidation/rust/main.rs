fn main() {
    let mut v = vec![1u64, 2];
    let mut total = 0;
    for x in &v { total += x; v.push(*x); }
    println!("{}", total);
}
