fn main() {
    let limit: usize = std::env::args().nth(1).expect("a limit").parse().expect("a number");
    let mut composite = vec![false; limit + 1];
    let mut count: u64 = 0;
    let mut sum: u64 = 0;
    let mut n: usize = 2;
    while n <= limit {
        if !composite[n] {
            count += 1;
            sum += n as u64;
            let mut multiple = n * n;
            while multiple <= limit {
                composite[multiple] = true;
                multiple += n;
            }
        }
        n += 1;
    }
    println!("{} primes up to {}, sum {}", count, limit, sum);
}
