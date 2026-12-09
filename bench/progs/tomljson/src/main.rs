use clap::Parser;
use derive_more::Display;
use serde::{Deserialize, Serialize};

/// Reads a TOML table and writes it back as JSON.
#[derive(Debug, Parser)]
struct Cli {
    /// A TOML document.
    document: String,
    /// Pretty-print the JSON.
    #[arg(long)]
    pretty: bool,
}

#[derive(Debug, Deserialize, Serialize)]
struct Package {
    name: String,
    #[serde(default)]
    version: Option<String>,
}

#[derive(Debug, Display)]
#[display("{name}@{version}")]
struct Shown<'a> {
    name: &'a str,
    version: &'a str,
}

fn main() {
    let cli = Cli::parse();
    let package: Package = toml::from_str(&cli.document).expect("valid TOML");
    let shown = Shown { name: &package.name, version: package.version.as_deref().unwrap_or("?") };
    let json = if cli.pretty { serde_json::to_string_pretty(&package) } else { serde_json::to_string(&package) };
    println!("{shown} {}", json.unwrap());
}
