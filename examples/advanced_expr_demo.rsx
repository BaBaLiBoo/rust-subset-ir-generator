// 表达式语法与语义综合正例：
// 引用、解引用、数组字面量与索引、函数调用、分组、元组与嵌套元组。
fn add_pair(mut x:i32, mut y:i32) -> i32 {
    return x + y;
}

fn advanced_expr_demo(mut a:i32, mut p:&mut i32, mut arr:[i32;3]) {
    // 引用与解引用
    &a;
    *p + 1;

    // 数组字面量与索引
    [1,2,3];
    arr[0];

    // 函数调用：实参可以是表达式
    add_pair(arr[0], *p);

    // 分组与元组（区分 (e) 和 (e,)）
    (a);
    (1,2);
    (a, arr[0] + 1);
    ((1,2), (3,4));
}
