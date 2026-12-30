fn main() {
    let mut v: Vec<u64> = vec![1, 2, 3];
    let s = &mut v[0..2];
    v.push(4);
    s[0] = 9;
}
