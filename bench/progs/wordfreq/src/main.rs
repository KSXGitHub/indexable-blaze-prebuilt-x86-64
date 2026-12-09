use std::collections::HashMap;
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
        } else if path.to_string_lossy().ends_with(".rs") {
            files.push(path);
        }
    }
}

fn main() {
    let root = std::env::args().nth(1).expect("a directory");
    let mut files: Vec<PathBuf> = Vec::new();
    collect(Path::new(&root), &mut files);
    let mut counts: HashMap<String, usize> = HashMap::new();
    let mut words: usize = 0;
    for file in &files {
        let text = fs::read_to_string(file).expect("a UTF-8 file");
        for word in text.split(|c: char| !(c.is_alphanumeric() || c == '_')) {
            if word.is_empty() {
                continue;
            }
            words += 1;
            *counts.entry(word.to_string()).or_insert(0) += 1;
        }
    }
    let mut top: Vec<(String, usize)> = counts.iter().map(|(word, count)| (word.clone(), *count)).collect();
    top.sort_by(|a, b| b.1.cmp(&a.1).then(a.0.cmp(&b.0)));
    println!("{} files, {} words, {} distinct", files.len(), words, counts.len());
    for (word, count) in top.iter().take(5) {
        println!("{} {}", count, word);
    }
}
