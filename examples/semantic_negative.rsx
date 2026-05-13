// 本文件是反例素材集合，不作为一个整体通过语义分析。
// 使用时请复制其中任意 fn main 块单独运行。

// 1. 未声明变量
// fn main() { a = 1; }

// 2. 未初始化变量
// fn main() { let mut a:i32; let mut b:i32 = a; }

// 3. 不可变变量赋值
// fn main() { let a:i32 = 1; a = 2; }

// 4. return 类型错误
// fn f() -> i32 { return; }

// 5. 参数错误
// fn add(mut a:i32, mut b:i32) -> i32 { return a + b; }
// fn main() { add(1); }

// 6. break / continue 错误
// fn main() { break; }
// fn main() { continue; }

// 7. 引用错误：不可变变量不能创建 &mut
// fn main() { let a:i32 = 1; let mut p:&mut i32 = &mut a; }

// 8. 引用错误：已有不可变借用时不能可变借用
// fn main() { let mut a:i32 = 1; let b = &a; let mut c = &mut a; }

// 9. 引用错误：不可变引用不能写入
// fn main() { let mut a:i32 = 1; let b = &a; *b = 2; }

// 10. 数组错误：长度不一致 / 越界 / 不可变元素赋值
// fn main() { let mut a:[i32;2] = [1,2,3]; }
// fn main() { let mut a = [1,2,3]; let x = a[3]; }
// fn main() { let a:[i32;3] = [1,2,3]; a[0] = 4; }

// 11. 元组错误：长度不一致 / 越界 / 不可变字段赋值
// fn main() { let mut t:(i32,i32) = (1,2,3); }
// fn main() { let mut t = (1,2); let x = t.2; }
// fn main() { let t:(i32,i32) = (1,2); t.0 = 3; }
