fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    std::thread::scope(|s| {
        let w = &v[0];
        let h = s.spawn(move || w.len());
        v.clear();
        println!("{}", h.join().unwrap());
    });
}
