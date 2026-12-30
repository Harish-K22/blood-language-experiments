fn main() {
    let mut v: Vec<usize> = vec![];
    v.push(v.len());
    v.push(v.len());
    println!("{:?}", v);
}
