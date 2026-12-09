use std::process::Command;

fn git(dir: &str, args: &[&str]) -> String {
    let output = Command::new("git").arg("-C").arg(dir).args(args).output().expect("git runs");
    String::from_utf8(output.stdout).expect("UTF-8 output")
}

fn main() {
    let dir = std::env::args().nth(1).expect("a repository");
    let head = git(&dir, &["rev-parse", "HEAD"]);
    let files = git(&dir, &["ls-files"]).lines().count();
    let commits = git(&dir, &["log", "--oneline", "-20"]).lines().count();
    let subject = git(&dir, &["log", "-1", "--format=%s"]);
    println!("{} {} files, {} commits listed, last: {}", head.trim(), files, commits, subject.trim());
}
