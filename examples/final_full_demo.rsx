fn add(mut x:i32, mut y:i32) -> i32 {
    return x + y;
}

fn square_mix(mut x:i32, mut y:i32) -> i32 {
    let mut t = x * x + x;
    t = t + x * y;
    t
}

fn main() {
    let mut base:i32 = 2;
    let mut called:i32 = add(base, 3);
    let mut mixed:i32 = square_mix(called, base);

    let mut shadow:i32 = 1;
    let shadow = shadow + mixed;
    let inferred = shadow + 1;

    let mut selected:i32 = if inferred > 0 {
        inferred
    } else {
        0
    };

    let mut blocked:i32 = {
        let mut t:i32 = selected * selected + selected;
        t = t + base;
        t
    };

    let mut from_loop:i32 = loop {
        if blocked > 10 {
            break blocked;
        } else {
            break 10;
        }
    };

    while from_loop > 0 {
        from_loop = from_loop - 1;
    }

    for mut i in 0..3 {
        selected = selected + i;
    }

    loop {
        break;
    }

    let borrow_unit = {
        let r = &selected;
    };
    let mut p:&mut i32 = &mut selected;
    *p = *p + 1;

    let mut arr:[[i32;2];2] = [[1,2],[3,4]];
    arr[0][1] = selected;
    let mut arr_value:i32 = arr[0][1];

    let mut tup:(i32,(i32,i32)) = (arr_value, (base, selected));
    tup.1.0 = from_loop;
    let mut one:(i32,) = (tup.0,);
    one.0 = one.0 + 1;
}
