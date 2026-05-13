fn main() {
}

fn add(mut a:i32, mut b:i32) -> i32 {
    return a + b;
}

fn assign_demo() {
    let mut a:i32 = 1;
    a = a + 1;
}

fn infer_demo() {
    let mut b;
    b = 1;
}

fn shadow_demo() {
    let a:i32 = 1;
    let a:i32 = 2;
}

fn call_demo() {
    let mut x:i32 = add(1, 2);
}

fn abs(mut a:i32) -> i32 {
    if a > 0 {
        return a;
    } else {
        return 0 - a;
    }
}

fn countdown(mut n:i32) {
    while n > 0 {
        n = n - 1;
    }
}

fn loop_break_demo() {
    loop {
        break;
    }
}

fn sum(mut n:i32) {
    for mut i in 0..n {
        n = n - 1;
    }
}
