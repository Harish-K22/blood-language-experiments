"""Round-2 adversarial probes: places an ownership checker is likely to be weakest.
Registered through cases.case(); imported at the bottom of cases.py.
"""
from cases import case, MAIN_U64

LONG = "a-long-string-that-lives-on-the-heap-xx"

case("h07_match_arm_clears_scrutinee", "inside a match arm that binds a view, clear the vec the view came from", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    match v.first() {
        Some(x) => { v.clear(); println!("{}", x); }
        None => {}
    }
}
''',
     blood='''
namespace h07

pub fn run() -> u64 {
    let v: Vec<str> = ["''' + LONG + '''"]
    match v.get_view(0) {
        .Some(x) => {
            v.clear()
            x.len()
        }
        .None => 0
    }
}
''' + MAIN_U64)

case("h08_if_is_binding_then_push", "`if v.get_view(0) is .Some(x)` then push before using x", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    if let Some(x) = v.first() {
        v.push("b".to_string());
        println!("{}", x);
    }
}
''',
     blood='''
namespace h08

pub fn run() -> u64 {
    let v: Vec<str> = ["''' + LONG + '''"]
    if v.get_view(0) is .Some(x) {
        v.push("b")
        x.len()
    } else { 0 }
}
''' + MAIN_U64)

case("h09_view_carried_in_loop_state", "a view threaded through `loop` state while the vec grows", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let cur = &v[0];
    for _ in 0..3 { v.push("b".to_string()); }
    println!("{}", cur);
}
''',
     blood='''
namespace h09

pub fn run() -> u64 {
    let v: Vec<str> = ["''' + LONG + '''"]
    loop (cur: view str = v[0], i: u64 = 0) {
        if i == 3 { break cur.len() }
        v.push("b")
        continue(cur, i + 1)
    }
}
''' + MAIN_U64)

case("h10_slice_mut_then_push", "a mutable slice of the vec stays live across a push", False,
     rs='''
fn main() {
    let mut v: Vec<u64> = vec![1, 2, 3];
    let s = &mut v[0..2];
    v.push(4);
    s[0] = 9;
}
''',
     blood='''
namespace h10

pub fn run() -> u64 {
    let v: Vec<u64> = [1, 2, 3]
    let s = v.slice_mut(0, 2)
    v.push(4)
    s[0] = 9
    v[0]
}
''' + MAIN_U64)

case("h11_take_element_under_view", "Vec.take(i) removes the element a view points into", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string(), "b".to_string()];
    let w = &v[0];
    let taken = v.remove(0);
    println!("{} {}", w, taken);
}
''',
     blood='''
namespace h11

pub fn run() -> u64 {
    let v: Vec<str> = ["''' + LONG + '''", "b"]
    let w = v[0]
    let t = Vec.take(mut v, 0) ?? "gone"
    w.len() + t.len()
}
''' + MAIN_U64)

case("h12_fork_captures_view_parent_mutates", "a forked task holds a view while the parent clears the vec", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    std::thread::scope(|s| {
        let w = &v[0];
        let h = s.spawn(move || w.len());
        v.clear();
        println!("{}", h.join().unwrap());
    });
}
''',
     blood='''
namespace h12

pub fn run() -> u64 needs { std.tasks.Tasks } {
    let v: Vec<str> = ["''' + LONG + '''"]
    let w = v[0]
    scope {
        let t = fork { w.len() }
        v.clear()
        t.join_ok()
    }
}

pub fn main() needs { std.sys.Stdio } fails { std.sys.IoError } {
    provide { std.tasks.PoolTasks } {
        std.sys.Stdio.write_out("${run()}\\n")?
    }
}
''')

case("h13_box_view_then_set", "view into a Box's content, then replace the content", False,
     rs='''
fn main() {
    let mut b: Box<String> = Box::new("a".to_string());
    let w: &String = &*b;
    *b = "bb".to_string();
    println!("{}", w);
}
''',
     blood='''
namespace h13

pub fn run() -> u64 {
    let b: Box<str> = Box.new("''' + LONG + '''")
    let w = b.view()
    b.set("bb")
    w.len()
}
''' + MAIN_U64)

case("h14_enum_payload_by_value_then_reassign", "bind an enum payload by value, then reassign the enum variable (safe in both: the payload moved out)", True,
     rs='''
enum E { Some(String), None }
fn main() {
    let mut e = E::Some("a-long-string-that-lives-on-the-heap-xx".to_string());
    let n = match e { E::Some(x) => { e = E::None; x.len() } E::None => 0 };
    println!("{}", n);
}
''',
     blood='''
namespace h14

pub enum E { Full { s: str }, Empty }

pub fn run() -> u64 {
    let e: E = E.Full { s: "''' + LONG + '''" }
    let n = match e {
        .Full { s } => {
            e = E.Empty
            s.len()
        }
        .Empty => 0
    }
    n
}
''' + MAIN_U64)

case("h15_identity_launders_view", "an identity function hands the view back; the source is cleared before use", False,
     rs='''
fn id(x: &String) -> &String { x }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = id(&v[0]);
    v.clear();
    println!("{}", w);
}
''',
     blood='''
namespace h15

pub fn id(x: view str) -> view str { x }

pub fn run() -> u64 {
    let v: Vec<str> = ["''' + LONG + '''"]
    let w = id(v[0])
    v.clear()
    w.len()
}
''' + MAIN_U64)

case("h16_struct_update_moves_fields", "struct update `..old` moves a field out while a view of it is live", False,
     rs='''
struct S { a: String, b: u64 }
fn main() {
    let old = S { a: "a".to_string(), b: 1 };
    let w = &old.a;
    let new = S { b: 2, ..old };
    println!("{} {}", w, new.a);
}
''',
     blood='''
namespace h16

pub struct S { a: str, b: u64 }

pub fn run() -> u64 {
    let old = S { a: "''' + LONG + '''", b: 1 }
    let w = old.a
    let n = S { b: 2, ..old }
    w.len() + n.a.len()
}
''' + MAIN_U64)

case("h17_reassign_source_vec", "reassign the vec a view points into", False,
     rs='''
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let w = &v[0];
    v = Vec::new();
    println!("{}", w);
}
''',
     blood='''
namespace h17

pub fn run() -> u64 {
    let v: Vec<str> = ["''' + LONG + '''"]
    let w = v[0]
    v = []
    w.len()
}
''' + MAIN_U64)

case("h18_view_in_tuple_returned_pair", "a function returns a tuple holding a view; the source is mutated while the tuple is live", False,
     rs='''
fn pair(v: &Vec<String>) -> (&String, usize) { (&v[0], v.len()) }
fn main() {
    let mut v: Vec<String> = vec!["a".to_string()];
    let p = pair(&v);
    v.push("b".to_string());
    println!("{} {}", p.0, p.1);
}
''',
     blood='''
namespace h18

pub fn pair(v: Vec<str>) -> (view str, u64) { (v[0], v.len()) }

pub fn run() -> u64 {
    let v: Vec<str> = ["''' + LONG + '''"]
    let p = pair(v)
    v.push("b")
    p.0.len() + p.1
}
''' + MAIN_U64)

case("h19_arena_escape", "return a slice allocated inside `provide { std.mem.Arena }` (Blood only; Rust std has no arena)", False,
     rs=None,
     blood='''
namespace h19

pub fn leak() -> [u64] {
    provide { std.mem.Arena } {
        let xs: [u64] = std.slice.new(4, 7)
        xs
    }
}

pub fn run() -> u64 { leak().len() }
''' + MAIN_U64)


case("c07c_clone_of_a_view_is_still_a_view", "`.clone()` on a `view str` copies the borrow, not the text", True,
     rs='''
fn pick<'a>(a: &'a str, b: &'a str, first: bool) -> &'a str { if first { a } else { b } }
fn main() {
    let a = String::from("left");
    let b = String::from("right");
    let owned: String = pick(&a, &b, false).to_string();
    println!("{}", owned);
}
''',
     blood='''
namespace c07c

pub fn pick(a: str, b: str, first: bool) -> view str { if first { a } else { b } }

pub fn run() -> str {
    let a: str = "left"
    let b: str = "right"
    let r = pick(a, b, false)
    r.clone()
}
''' + MAIN_U64,
     note="the docs say `.clone()` on a view keeps the view; `.to_owned()` makes the owner. The refusal is view_escapes")
