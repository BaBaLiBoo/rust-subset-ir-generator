fn undeclared() {
    a = 1;
}

fn uninitialized() {
    let mut a:i32;
    let mut b:i32 = a;
}

fn immutable_reassign() {
    let a:i32 = 1;
    a = 2;
}

fn type_mismatch() {
    let mut a:i32 = 1 == 1;
}

fn missing_return_value() -> i32 {
    return;
}

fn unit_returns_value() {
    return 1;
}

fn undefined_function() {
    foo();
}

fn bad_arg_count() {
    needs_two(1);
}

fn bad_arg_type() {
    needs_i32(1 == 1);
}

fn break_outside() {
    break;
}

fn continue_outside() {
    continue;
}

fn needs_two(mut a:i32, mut b:i32) -> i32 {
    return a + b;
}

fn needs_i32(mut a:i32) {
}
