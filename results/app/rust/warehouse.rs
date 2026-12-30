// Rust counterpart of ../blood/main.blood. One file, three `report` strategies selected with
//   --cfg 'variant="naive"'   the direct translation (expected: borrow-check error)
//   --cfg 'variant="clone"'   clone the label so no borrow is held across the helper calls
//   --cfg 'variant="split"'   helpers take the single column they change, not the whole struct
// Optional: --cfg count_allocs prints the allocation count of `report` to stderr.
use std::io::{Read, Write};

struct Catalog {
    names: Vec<String>,
    stock: Vec<u64>,
    audit: Vec<String>,
}

#[derive(Debug, PartialEq)]
struct BadRow(u64);

impl Catalog {
    fn empty() -> Catalog { Catalog { names: vec![], stock: vec![], audit: vec![] } }
    fn add(&mut self, name: String, qty: u64) {
        self.names.push(name);
        self.stock.push(qty);
    }
}

#[cfg(any(variant = "naive", variant = "clone"))]
impl Catalog {
    /// Raises item `i` by `n`. Writes only the stock column.
    fn restock(&mut self, i: usize, n: u64) { self.stock[i] += n; }
    /// Appends to the audit trail. Writes only the audit column.
    fn note(&mut self, msg: String) { self.audit.push(msg); }
}

#[cfg(variant = "split")]
mod columns {
    pub fn restock(stock: &mut [u64], i: usize, n: u64) { stock[i] += n; }
    pub fn note(audit: &mut Vec<String>, msg: String) { audit.push(msg); }
}

fn parse(text: &str) -> Result<Catalog, BadRow> {
    let mut c = Catalog::empty();
    for (k, line) in text.lines().enumerate() {
        let row = k as u64 + 1;
        if line.trim().is_empty() { continue; }
        let (name, qty) = line.split_once(',').ok_or(BadRow(row))?;
        let qty: u64 = qty.trim().parse().map_err(|_| BadRow(row))?;
        c.add(name.trim().to_string(), qty);
    }
    Ok(c)
}

// snippet:report_naive
#[cfg(variant = "naive")]
fn report(c: &mut Catalog, floor: u64) -> Vec<String> {
    let mut out = Vec::new();
    for i in 0..c.names.len() {
        let label = &c.names[i];
        if c.stock[i] < floor {
            c.restock(i, floor - c.stock[i]);
            c.note(format!("restocked {label}"));
        }
        out.push(format!("{label}:{}", c.stock[i]));
    }
    out
}
// end-snippet

// snippet:report_clone
#[cfg(variant = "clone")]
fn report(c: &mut Catalog, floor: u64) -> Vec<String> {
    let mut out = Vec::new();
    for i in 0..c.names.len() {
        let label = c.names[i].clone();
        if c.stock[i] < floor {
            c.restock(i, floor - c.stock[i]);
            c.note(format!("restocked {label}"));
        }
        out.push(format!("{label}:{}", c.stock[i]));
    }
    out
}
// end-snippet

// snippet:report_split
#[cfg(variant = "split")]
fn report(c: &mut Catalog, floor: u64) -> Vec<String> {
    let mut out = Vec::new();
    for i in 0..c.names.len() {
        let label = &c.names[i];
        if c.stock[i] < floor {
            let need = floor - c.stock[i];
            columns::restock(&mut c.stock, i, need);
            columns::note(&mut c.audit, format!("restocked {label}"));
        }
        out.push(format!("{label}:{}", c.stock[i]));
    }
    out
}
// end-snippet

#[cfg(count_allocs)]
mod counting {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
    pub static ALLOCS: AtomicU64 = AtomicU64::new(0);
    pub struct Counting;
    unsafe impl GlobalAlloc for Counting {
        unsafe fn alloc(&self, l: Layout) -> *mut u8 { ALLOCS.fetch_add(1, Relaxed); System.alloc(l) }
        unsafe fn dealloc(&self, p: *mut u8, l: Layout) { System.dealloc(p, l) }
        unsafe fn realloc(&self, p: *mut u8, l: Layout, n: usize) -> *mut u8 {
            ALLOCS.fetch_add(1, Relaxed);
            System.realloc(p, l, n)
        }
    }
}
#[cfg(count_allocs)]
#[global_allocator]
static A: counting::Counting = counting::Counting;

#[cfg(not(test))]
fn main() {
    let floor: u64 = match std::env::args().nth(1) {
        Some(a) => match a.parse() { Ok(v) => v, Err(_) => { eprintln!("number too large"); std::process::exit(3) } },
        None => 10,
    };
    let mut text = String::new();
    if std::io::stdin().read_to_string(&mut text).is_err() { eprintln!("io error"); std::process::exit(4) }
    let mut c = match parse(&text) {
        Ok(c) => c,
        Err(BadRow(row)) => { eprintln!("bad row {row}"); std::process::exit(2) }
    };
    #[cfg(count_allocs)]
    let before = counting::ALLOCS.load(std::sync::atomic::Ordering::Relaxed);
    let lines = report(&mut c, floor);
    #[cfg(count_allocs)]
    eprintln!("allocs={}", counting::ALLOCS.load(std::sync::atomic::Ordering::Relaxed) - before);
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for l in &lines { writeln!(out, "{l}").unwrap(); }
    writeln!(out, "restocked={}", c.audit.len()).unwrap();
    out.flush().unwrap();
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_skips_blanks_and_trims_fields() {
        let c = parse("bolt, 4\n\nnut,12\n").unwrap();
        assert_eq!(c.names, ["bolt", "nut"]);
        assert_eq!(c.stock, [4, 12]);
    }

    #[test]
    fn report_raises_items_below_the_floor_and_logs_them() {
        let mut c = parse("bolt,4\nnut,12\nwasher,0\n").unwrap();
        let lines = report(&mut c, 10);
        assert_eq!(lines, ["bolt:10", "nut:12", "washer:10"]);
        assert_eq!(c.audit, ["restocked bolt", "restocked washer"]);
    }

    #[test]
    fn a_second_report_changes_nothing() {
        let mut c = parse("bolt,4\nnut,12\n").unwrap();
        let first = report(&mut c, 10);
        let second = report(&mut c, 10);
        assert_eq!(first, second);
        assert_eq!(c.audit.len(), 1);
    }

    #[test]
    fn bad_rows_carry_their_row_number() {
        assert_eq!(parse("a,1\nb\n").err(), Some(BadRow(2)));
        assert_eq!(parse("a,1\nb,x\n").err(), Some(BadRow(2)));
    }

    #[test]
    fn the_floor_is_reached_and_the_audit_counts_exactly_the_low_items() {
        // deterministic stand-in for the seeded Blood property: a fixed xorshift stream
        let mut s: u64 = 0x2545F4914F6CDD1D;
        for _ in 0..200 {
            let mut next = |m: u64| { s ^= s << 13; s ^= s >> 7; s ^= s << 17; s % m };
            let n = next(20);
            let mut c = Catalog::empty();
            let mut low = 0;
            for i in 0..n {
                let q = next(30);
                if q < 12 { low += 1; }
                c.add(format!("item{i}"), q);
            }
            report(&mut c, 12);
            assert_eq!(c.audit.len(), low);
            assert!(c.stock.iter().all(|&q| q >= 12));
        }
    }
}
