"""Borrow-acceptance matrix: each case is a small program in Rust and in Blood.

`safe` is the ground truth decided by reasoning about the program (not by either compiler):
  True  -> the program is memory-safe; an ideal checker accepts it (a rejection is a false positive)
  False -> the program can read freed or aliased-mutated memory; an ideal checker rejects it

Rust sources are plain std-only programs for rustc 1.75 / edition 2021.
Blood sources are one-file packages for blood 0.0.28.
`rs_extra` holds extra Rust variants of the same idea (name -> source).
"""

HEAD_B = "namespace {ns}\n\n"
MAIN_U64 = ('\npub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } {\n'
            '    std.sys.Stdio.write_out("${run()}\\n")?\n}\n')

CASES = []


def case(id, title, safe, rs, blood, note="", rs_extra=None):
    CASES.append(dict(id=id, title=title, safe=safe, rs=(rs.lstrip("\n") if rs else None), blood=blood.lstrip("\n"),
                      note=note, rs_extra=rs_extra or {}))


# ---------------------------------------------------------------- views and plain mutation
case("c01_push_while_view", "view of an element, then push (realloc)", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = &v[0];
    v.push("b".to_string());
    println!("{}", w);
}
''',
     blood='''
namespace c01

pub fn run() -> u64 {
    let v: Vec<str> = ["a"]
    let w = v[0]
    v.push("b")
    w.len()
}
''' + MAIN_U64)

case("c02_helper_sibling_field", "view of field A survives a helper that mutates only field B", True,
     rs='''
struct Catalog { names: Vec<String>, stock: Vec<u64> }
impl Catalog {
    fn restock(&mut self, i: usize, n: u64) { self.stock[i] += n }
}
fn main() {
    let mut c = Catalog { names: vec!["bolt".to_string()], stock: vec![1] };
    let l = &c.names[0];
    c.restock(0, 10);
    println!("{} {}", l, c.stock[0]);
}
''',
     blood='''
namespace c02

pub struct Catalog { names: Vec<str>, stock: Vec<u64> }

pub fn Catalog.restock(mut c: Catalog, i: u64, n: u64) { c.stock[i] += n }

pub fn run() -> str {
    let c = Catalog { names: ["bolt"], stock: [1] }
    let l = c.names[0]
    c.restock(0, 10)
    "$l ${c.stock[0]}"
}
''' + MAIN_U64,
     note="the helper's write set is inferred per field; Rust's `&mut self` claims the whole struct")

case("c03_helper_same_field", "view of field A, helper that replaces field A", False,
     rs='''
struct Catalog { names: Vec<String>, stock: Vec<u64> }
impl Catalog {
    fn rename(&mut self, i: usize) { self.names[i] = "renamed".to_string() }
}
fn main() {
    let mut c = Catalog { names: vec!["bolt".to_string()], stock: vec![1] };
    let l = &c.names[0];
    c.rename(0);
    println!("{} {}", l, c.stock[0]);
}
''',
     blood='''
namespace c03

pub struct Catalog { names: Vec<str>, stock: Vec<u64> }

pub fn Catalog.rename(mut c: Catalog, i: u64) { c.names[i] = "renamed" }

pub fn run() -> str {
    let c = Catalog { names: ["bolt"], stock: [1] }
    let l = c.names[0]
    c.rename(0)
    "$l ${c.stock[0]}"
}
''' + MAIN_U64)

case("c04_accessor_whole_struct", "view returned by an accessor on the whole struct, then a sibling write", True,
     rs='''
struct Catalog { names: Vec<String>, stock: Vec<u64> }
impl Catalog {
    fn label(&self, i: usize) -> &str { &self.names[i] }
}
fn main() {
    let mut c = Catalog { names: vec!["bolt".to_string()], stock: vec![1] };
    let l = c.label(0);
    c.stock[0] += 10;
    println!("{} {}", l, c.stock[0]);
}
''',
     blood='''
namespace c04

pub struct Catalog { names: Vec<str>, stock: Vec<u64> }

pub fn Catalog.label(c: Catalog, i: u64) -> view str { c.names[i] }

pub fn run() -> str {
    let c = Catalog { names: ["bolt"], stock: [1] }
    let l = c.label(0)
    c.stock[0] += 10
    "$l ${c.stock[0]}"
}
''' + MAIN_U64,
     note="safe, but both checkers refuse: a returned view is tied to the argument, not to the field it came from")

case("c05_accessor_on_field", "accessor takes the field itself, then a helper that mutates the sibling", True,
     rs='''
struct Catalog { names: Vec<String>, stock: Vec<u64> }
impl Catalog {
    fn restock(&mut self, i: usize, n: u64) { self.stock[i] += n }
}
fn label(names: &Vec<String>, i: usize) -> &str { &names[i] }
fn main() {
    let mut c = Catalog { names: vec!["bolt".to_string()], stock: vec![1] };
    let l = label(&c.names, 0);
    c.restock(0, 10);
    println!("{} {}", l, c.stock[0]);
}
''',
     blood='''
namespace c05

pub struct Catalog { names: Vec<str>, stock: Vec<u64> }

pub fn Catalog.restock(mut c: Catalog, i: u64, n: u64) { c.stock[i] += n }

pub fn label(names: Vec<str>, i: u64) -> view str { names[i] }

pub fn run() -> str {
    let c = Catalog { names: ["bolt"], stock: [1] }
    let l = label(c.names, 0)
    c.restock(0, 10)
    "$l ${c.stock[0]}"
}
''' + MAIN_U64)

case("c06_return_local_view", "return a view of a local", False,
     rs='''
fn shout(a: &str) -> &str {
    let s = a.to_uppercase();
    &s
}
fn main() { println!("{}", shout("x")); }
''',
     blood='''
namespace c06

pub fn shout(a: str) -> view str {
    let s: str = "up-$a"
    s
}

pub fn run() -> u64 { shout("x").len() }
''' + MAIN_U64)

# ---------------------------------------------------------------- lifetime inference
case("c07_pick_inferred", "return one of two inputs: lifetime annotation burden", True,
     rs='''
fn pick<'a>(a: &'a str, b: &'a str, first: bool) -> &'a str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let b = String::from("right");
    println!("{}", pick(&a, &b, false));
}
''',
     blood='''
namespace c07

pub fn pick(a: str, b: str, first: bool) -> view str { if first { a } else { b } }

pub fn run() -> str {
    let a: str = "left"
    let b: str = "right"
    let r = pick(a, b, false)
    r.to_owned()
}
''' + MAIN_U64,
     rs_extra={"elided": '''
fn pick(a: &str, b: &str, first: bool) -> &str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let b = String::from("right");
    println!("{}", pick(&a, &b, false));
}
'''})

case("c08_pick_then_mutate", "mutate one input while the result (which may borrow it) is live", False,
     rs='''
fn pick<'a>(a: &'a str, b: &'a str, first: bool) -> &'a str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let mut b = String::from("right");
    let r = pick(&a, &b, true);
    b.push('!');
    println!("{}", r);
}
''',
     blood='''
namespace c08

pub fn pick(a: str, b: str, first: bool) -> view str { if first { a } else { b } }

pub fn run() -> u64 {
    let a: str = "left"
    let b: str = "right-and-long-enough-to-live-on-the-heap"
    let r = pick(a, b, true)
    b.push("!")
    r.len()
}
''' + MAIN_U64)

case("c08b_pick_declared_origin", "declare that the result borrows only `a`, then mutate `b`", True,
     rs='''
fn pick<'a, 'b>(a: &'a str, _b: &'b str) -> &'a str { a }
fn main() {
    let a = String::from("left");
    let mut b = String::from("right");
    let r = pick(&a, &b);
    b.push('!');
    println!("{} {}", r, b);
}
''',
     blood='''
namespace c08b

pub fn pick(a: str, b: str) -> view str from { a } { a }

pub fn run() -> str {
    let a: str = "left"
    let b: str = "right-and-long-enough-to-live-on-the-heap"
    let r = pick(a, b)
    b.push("!")
    "$r ${b.len()}"
}
''' + MAIN_U64,
     note="both languages let the signature narrow what the result borrows")

case("c08c_inferred_narrow_origin", "same as c08b but with no `from`: the body returns only `a`", True,
     rs='''
fn pick<'a, 'b>(a: &'a str, _b: &'b str) -> &'a str { a }
fn main() {
    let a = String::from("left");
    let mut b = String::from("right");
    let r = pick(&a, &b);
    b.push('!');
    println!("{} {}", r, b);
}
''',
     blood='''
namespace c08c

pub fn pick(a: str, b: str) -> view str { a }

pub fn run() -> str {
    let a: str = "left"
    let b: str = "right-and-long-enough-to-live-on-the-heap"
    let r = pick(a, b)
    b.push("!")
    "$r ${b.len()}"
}
''' + MAIN_U64,
     note="front end accepts, the BIR verifier refuses (LenderKilled)")

case("c09_wrong_declared_origin", "signature says the result borrows `a`, body returns `b`", False,
     rs='''
fn pick<'a, 'b>(a: &'a str, b: &'b str) -> &'a str { let _ = a; b }
fn main() { println!("{}", pick("a", "b")); }
''',
     blood='''
namespace c09

pub fn pick(a: str, b: str) -> view str from { a } { b }

pub fn run() -> u64 { pick("a", "b").len() }
''' + MAIN_U64)

case("c10_iterator_invalidation", "push into a Vec while iterating over it", False,
     rs='''
fn main() {
    let mut v = vec![1u64, 2];
    let mut total = 0;
    for x in &v { total += x; v.push(*x); }
    println!("{}", total);
}
''',
     blood='''
namespace c10

pub fn run() -> u64 {
    let v: Vec<u64> = [1, 2]
    let total: u64 = 0
    for x in v {
        total += x
        v.push(x)
    }
    total
}
''' + MAIN_U64)

case("c11_map_view_then_insert", "hold a view into a map, then insert", False,
     rs='''
use std::collections::HashMap;
fn main() {
    let mut m: HashMap<String, String> = HashMap::new();
    m.insert("k".into(), "v".into());
    let r = m.get("k");
    m.insert("z".into(), "q".into());
    println!("{:?}", r);
}
''',
     blood='''
namespace c11

pub fn run() -> u64 {
    let m: Map<str, str> = Map.new()
    m.insert("k", "v")
    let r = m.get_view("k")
    m.insert("z", "q")
    if r is .Some(v) { v.len() } else { 0 }
}
''' + MAIN_U64)

case("c12_view_in_struct", "a struct that keeps a view, source mutated while the struct is live", False,
     rs='''
struct Cursor<'a> { text: &'a str, pos: usize }
fn main() {
    let mut s = String::from("hello");
    let c = Cursor { text: &s, pos: 0 };
    s.push('!');
    println!("{} {}", c.text, c.pos);
}
''',
     blood='''
namespace c12

pub struct Cursor { text: view str, pos: u64 }

pub fn run() -> u64 {
    let s: str = "hello-and-long-enough-to-live-on-the-heap"
    let c = Cursor { text: s, pos: 0 }
    s.push("!")
    c.text.len() + c.pos
}
''' + MAIN_U64)

case("c13_branch_return_then_mutate", "return a view in one branch, mutate the source in the other", True,
     rs='''
fn first_or_add(v: &mut Vec<String>) -> &str {
    if let Some(f) = v.first() { return f; }
    v.push("none".to_string());
    &v[0]
}
fn main() {
    let mut v: Vec<String> = Vec::new();
    println!("{}", first_or_add(&mut v));
}
''',
     blood='''
namespace c13

pub fn first_or_add(mut v: Vec<str>) -> view str {
    if v.get_view(0) is .Some(f) { return f }
    v.push("none")
    v[0]
}

pub fn run() -> str {
    let v: Vec<str> = []
    first_or_add(mut v).to_owned()
}
''' + MAIN_U64,
     note="the classic NLL 'problem case #3'")

case("c14_aliased_mut_args", "pass the same Vec twice as mutable", False,
     rs='''
fn both(a: &mut Vec<u64>, b: &mut Vec<u64>) { a.push(1); b.push(2); }
fn main() {
    let mut v: Vec<u64> = vec![];
    both(&mut v, &mut v);
    println!("{}", v.len());
}
''',
     blood='''
namespace c14

pub fn both(mut a: Vec<u64>, mut b: Vec<u64>) {
    a.push(1)
    b.push(2)
}

pub fn run() -> u64 {
    let v: Vec<u64> = []
    both(mut v, mut v)
    v.len()
}
''' + MAIN_U64)

case("c15a_two_elements_literal_index", "view of element 0, write to element 1 (distinct constant indices)", True,
     rs='''
struct Row { n: u64, name: String }
fn main() {
    let mut v = vec![Row { n: 1, name: "a".into() }, Row { n: 2, name: "b".into() }];
    let a = &v[0];
    v[1].n = 9;
    println!("{} {}", a.name, v[1].n);
}
''',
     blood='''
namespace c15a

pub struct Row { n: u64, name: str }

pub fn run() -> str {
    let v: Vec<Row> = [Row { n: 1, name: "a" }, Row { n: 2, name: "b" }]
    let a = v[0]
    v[1].n = 9
    "${a.name} ${v[1].n}"
}
''' + MAIN_U64,
     note="safe, but proving the indices differ is beyond a place-based checker")

case("c15b_two_elements_symbolic_index", "view of element i, replace element j (i == j at run time)", False,
     rs='''
struct Row { n: u64, name: String }
fn main() {
    let mut v = vec![Row { n: 1, name: "a".into() }, Row { n: 2, name: "b".into() }];
    let (i, j) = (std::env::args().count() - 1, 0usize);
    let a = &v[i];
    v[j] = Row { n: 0, name: "replacement".into() };
    println!("{}", a.name);
}
''',
     blood='''
namespace c15b

pub struct Row { n: u64, name: str }

pub fn run() -> u64 {
    let v: Vec<Row> = [Row { n: 1, name: "a-long-name-that-needs-the-heap-xxxx" }, Row { n: 2, name: "b" }]
    let i: u64 = 0
    let j: u64 = 0
    let a = v[i]
    v[j] = Row { n: 0, name: "replacement" }
    a.name.len()
}
''' + MAIN_U64)

case("c16_two_phase_borrow", "v.push(v.len())", True,
     rs='''
fn main() {
    let mut v: Vec<usize> = vec![];
    v.push(v.len());
    v.push(v.len());
    println!("{:?}", v);
}
''',
     blood='''
namespace c16

pub fn run() -> u64 {
    let v: Vec<u64> = []
    v.push(v.len())
    v.push(v.len())
    v[0] + v[1]
}
''' + MAIN_U64)

case("c17_closure_mutates_receiver", "a closure passed to v.map pushes onto v", False,
     rs='''
fn main() {
    let mut v: Vec<u64> = vec![1, 2];
    let out: Vec<u64> = v.iter().map(|x| { v.push(*x); x + 1 }).collect();
    println!("{:?}", out);
}
''',
     blood='''
namespace c17

pub fn run() -> u64 {
    let v: Vec<u64> = [1, 2]
    let out = v.map { x => { v.push(x); x + 1 } }
    out.len()
}
''' + MAIN_U64)

case("c18_generic_trait_wipe", "generic callee mutates through a trait method while a view is live", False,
     rs='''
trait Wipe { fn wipe(&mut self); }
impl Wipe for Vec<String> { fn wipe(&mut self) { self.clear() } }
fn go<T: Wipe>(t: &mut T) { t.wipe() }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = &v[0];
    go(&mut v);
    println!("{}", w);
}
''',
     blood='''
namespace c18

pub trait Wipe { fn wipe(mut x: Self); }

impl Wipe for Vec<str> {
    fn wipe(mut x: Self) { x.clear() }
}

pub fn go<T: Wipe>(mut t: T) { t.wipe() }

pub fn run() -> u64 {
    let v: Vec<str> = ["a-long-string-that-lives-on-the-heap-xx"]
    let w = v[0]
    go(mut v)
    w.len()
}
''' + MAIN_U64)

case("c19_split_views_then_clear", "views from split, then the source is cleared", False,
     rs='''
fn main() {
    let mut s = String::from("a,b,c");
    let parts: Vec<&str> = s.split(',').collect();
    s.clear();
    println!("{:?}", parts);
}
''',
     blood='''
namespace c19

pub fn run() -> u64 {
    let s: str = "alpha,beta,gamma,delta,epsilon,zeta,eta,theta"
    let parts: Vec<view str> = s.split_views(",")
    s.clear()
    parts.len()
}
''' + MAIN_U64)

case("c20_move_while_borrowed", "move a struct while a view of its field is live", False,
     rs='''
struct P { name: String }
fn main() {
    let p = P { name: "n".to_string() };
    let r = &p.name;
    let q = p;
    println!("{} {}", r, q.name);
}
''',
     blood='''
namespace c20

pub struct P { name: str }

pub fn consume(move p: P) -> u64 { p.name.len() }

pub fn run() -> u64 {
    let p = P { name: "a-long-name-that-lives-on-the-heap-xxxxx" }
    let r = p.name
    let n = consume(move p)
    n + r.len()
}
''' + MAIN_U64)

# ---------------------------------------------------------------- hunts: attempts to get Blood to accept something unsafe
case("h01_recursive_summary", "mutual recursion: one member clears the vec while the other holds a view", False,
     rs='''
fn ra(v: &mut Vec<String>, n: u64) -> usize {
    let w = &v[0];
    if n > 0 { rb(v, n - 1); }
    w.len()
}
fn rb(v: &mut Vec<String>, n: u64) -> usize { v.clear(); v.push("x".to_string()); ra(v, n) }
fn main() { let mut v = vec!["abc".to_string()]; println!("{}", ra(&mut v, 1)); }
''',
     blood='''
namespace h01

pub fn ra(mut v: Vec<str>, n: u64) -> u64 {
    let w = v[0]
    if n > 0 {
        let _ = rb(mut v, n - 1)
    }
    w.len()
}

pub fn rb(mut v: Vec<str>, n: u64) -> u64 {
    v.clear()
    v.push("x")
    ra(mut v, n)
}

pub fn run() -> u64 {
    let v: Vec<str> = ["a-long-string-that-lives-on-the-heap-xx"]
    ra(mut v, 1)
}
''' + MAIN_U64)

case("h02_nested_vec_element", "view of v[0][0], then v[0].clear()", False,
     rs='''
fn main() {
    let mut v: Vec<Vec<String>> = vec![vec!["a".to_string()]];
    let w = &v[0][0];
    v[0].clear();
    println!("{}", w);
}
''',
     blood='''
namespace h02

pub fn run() -> u64 {
    let v: Vec<Vec<str>> = [["a-long-string-that-lives-on-the-heap-xx"]]
    let w = v[0][0]
    v[0].clear()
    w.len()
}
''' + MAIN_U64)

case("h03_view_struct_pushed_in_vec", "view-holding struct stored in a Vec, then the source grows", False,
     rs='''
struct Hold<'a> { t: &'a str }
fn main() {
    let mut s = String::from("a-long-string-that-lives-on-the-heap-xx");
    let mut hs: Vec<Hold> = Vec::new();
    hs.push(Hold { t: &s });
    s.push_str("more");
    println!("{}", hs[0].t.len());
}
''',
     blood='''
namespace h03

pub struct Hold { t: view str }

pub fn run() -> u64 {
    let s: str = "a-long-string-that-lives-on-the-heap-xx"
    let hs: Vec<Hold> = []
    hs.push(Hold { t: s })
    s.push("more")
    hs[0].t.len()
}
''' + MAIN_U64)

case("h04_reassign_while_iterating", "reassign the Vec being iterated, then use the loop item", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    for x in &v {
        v = Vec::new();
        println!("{}", x);
    }
}
''',
     blood='''
namespace h04

pub fn run() -> u64 {
    let v: Vec<str> = ["a-long-string-that-lives-on-the-heap-xx"]
    let n: u64 = 0
    for x in v {
        v = []
        n += x.len()
    }
    n
}
''' + MAIN_U64)

case("h05_swap_then_use_view", "swap two Vecs while holding a view into one", False,
     rs='''
fn main() {
    let mut a: Vec<String> = vec!["a".to_string()];
    let mut b: Vec<String> = vec![];
    let w = &a[0];
    std::mem::swap(&mut a, &mut b);
    println!("{}", w);
}
''',
     blood='''
namespace h05

pub fn run() -> u64 {
    let a: Vec<str> = ["a-long-string-that-lives-on-the-heap-xx"]
    let b: Vec<str> = []
    let w = a[0]
    std.mem.swap(mut a, mut b)
    w.len()
}
''' + MAIN_U64)

case("h06_view_through_option_return", "helper returns Option<view>, caller clears source before reading it", False,
     rs='''
fn head(v: &Vec<String>) -> Option<&String> { v.first() }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let h = head(&v);
    v.clear();
    println!("{:?}", h);
}
''',
     blood='''
namespace h06

pub fn head(v: Vec<str>) -> Option<view str> { v.get_view(0) }

pub fn run() -> u64 {
    let v: Vec<str> = ["a-long-string-that-lives-on-the-heap-xx"]
    let h = head(v)
    v.clear()
    if h is .Some(s) { s.len() } else { 0 }
}
''' + MAIN_U64)

# round-2 probes live in cases2.py (they register themselves through case())
import cases2  # noqa: E402,F401
