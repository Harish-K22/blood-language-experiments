struct Cursor<'a> { text: &'a str, pos: usize }
fn main() {
    let mut s = String::from("hello");
    let c = Cursor { text: &s, pos: 0 };
    s.push('!');
    println!("{} {}", c.text, c.pos);
}
