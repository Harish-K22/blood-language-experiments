fn main() {
    let mut s = String::from("a,b,c");
    let parts: Vec<&str> = s.split(',').collect();
    s.clear();
    println!("{:?}", parts);
}
