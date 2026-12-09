use serde_json::Value;

fn main() {
    let path = std::env::args().nth(1).expect("a JSON file");
    let text = std::fs::read_to_string(&path).expect("a readable file");
    let value: Value = serde_json::from_str(&text).expect("valid JSON");
    let items = value["items"].as_array().expect("an array of items");
    let mut cents: i64 = 0;
    let mut tagged: usize = 0;
    for item in items {
        cents += item["cents"].as_i64().unwrap_or(0);
        let tags = item["tags"].as_array().expect("an array of tags");
        if !tags.is_empty() {
            tagged += 1;
        }
    }
    let again = serde_json::to_string(&value).expect("serialisable");
    println!("{} items, {} cents, {} tagged, {} bytes", items.len(), cents, tagged, again.len());
}
