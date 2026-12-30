fn main() {
    let mut v: Vec<u64> = vec![1, 2];
    let out: Vec<u64> = v.iter().map(|x| { v.push(*x); x + 1 }).collect();
    println!("{:?}", out);
}
