fn add(mut a:i32, mut b:i32) -> i32 {
    return a + b;
}

fn main() {
    let mut x:i32 = 1;
    let y:i32 = 2;
    let mut z = add(x, y);

    if z > 0 {
        z = z + 1;
    } else {
        z = 0;
    }

    while z > 0 {
        z = z - 1;
        if z == 2 {
            continue;
        }
        if z == 1 {
            break;
        }
    }

    for mut i in 0..3 {
        x = x + i;
    }

    loop {
        x = x + 1;
        break;
    }

    let mut arr:[i32;3] = [1,2,3];
    arr[0] = z;
    let mut first:i32 = arr[0];

    let mut tup:(i32,i32) = (first, z);
    tup.0 = 10;

    let mut p:&mut i32 = &mut x;
    *p = 5;
}
