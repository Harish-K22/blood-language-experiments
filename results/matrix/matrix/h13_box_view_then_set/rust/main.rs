fn main() {
    let mut b: Box<String> = Box::new("a".to_string());
    let w: &String = &*b;
    *b = "bb".to_string();
    println!("{}", w);
}
