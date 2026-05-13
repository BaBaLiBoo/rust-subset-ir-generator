fn add(mut a:i32, mut b:i32) -> i32 {
    return a + b;
}

fn main() {
    // 类型推断、函数调用与 shadowing
    let mut x:i32 = 1;
    let x:i32 = x + 1;
    let mut y = add(x, 2);

    // if / else
    if y > 0 {
        y = y + 1;
    } else {
        y = 0;
    }

    // while + continue / break
    while y > 0 {
        y = y - 1;
        if y == 2 { continue; }
        if y == 1 { break; }
    }

    // for
    for mut i in 0..3 {
        y = y + i;
    }

    // loop
    loop {
        y = y - 1;
        break;
    }

    // 引用与可变引用
    let a:i32 = 10;
    let b:&i32 = &a;
    let c:&i32 = &a;
    let mut m:i32 = 1;
    let mut p:&mut i32 = &mut m;
    *p = 2;

    // 数组与元组
    let mut arr:[i32;3] = [1,2,3];
    arr[0] = y;
    let mut first:i32 = arr[0];
    let mut tup:(i32,i32) = (first, y);
    tup.0 = 5;
}
