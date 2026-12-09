use regex::Regex;
use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};

fn collect(dir: &Path, files: &mut Vec<PathBuf>) {
    let mut entries: Vec<PathBuf> = Vec::new();
    for entry in fs::read_dir(dir).expect("a readable directory") {
        entries.push(entry.expect("an entry").path());
    }
    entries.sort();
    for path in entries {
        if path.is_dir() {
            collect(&path, files);
        } else if path.to_string_lossy().ends_with(".md") {
            files.push(path);
        }
    }
}

fn main() {
    let root = std::env::args().nth(1).expect("a directory");
    let mut files: Vec<PathBuf> = Vec::new();
    collect(Path::new(&root), &mut files);
    let pattern = Regex::new(r"(?:^|[^0-9A-Za-z_/])#([0-9]+)(?-u:\b)").expect("a valid pattern");
    let mut numbers: BTreeSet<u64> = BTreeSet::new();
    let mut found: usize = 0;
    for file in &files {
        let text = fs::read_to_string(file).expect("a UTF-8 file");
        for captures in pattern.captures_iter(&text) {
            found += 1;
            numbers.insert(captures.get(1).expect("a number").as_str().parse().expect("digits"));
        }
    }
    let highest = numbers.iter().next_back().copied().unwrap_or(0);
    println!("{} files, {} references, {} distinct, highest {}", files.len(), found, numbers.len(), highest);
}
