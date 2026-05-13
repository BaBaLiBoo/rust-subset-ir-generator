# 典型负例集合：每个片段单独复制运行，整体文件不要求一次通过。

# 1. 单元素元组长度不匹配
# fn main() { let mut t:(i32,) = (1,2); }

# 2. BlockExpr 无尾表达式是 unit，不能赋给 i32
# fn main() { let mut x:i32 = { let mut t:i32 = 1; }; }

# 3. if 表达式必须有 else
# fn main() { let mut a:i32 = 1; let mut b:i32 = if a > 0 { 1 }; }

# 4. if 表达式分支类型必须一致
# fn main() { let mut a:i32 = 1; let mut b:i32 = if a > 0 { 1 } else { 1 == 1 }; }

# 5. loop 表达式需要 break 值
# fn main() { let mut a:i32 = loop { break; }; }

# 6. loop 表达式所有 break 值类型必须一致
# fn main() { let mut a:i32 = loop { if 1 == 1 { break 1; } else { break 1 == 1; } }; }

# 7. 循环外不能 break expr
# fn main() { break 2; }

# 8. 函数尾表达式返回类型不匹配
# fn f() -> i32 { 1 == 1 }

# 9. 不可变变量不能赋值
# fn main() { let x:i32 = 1; x = 2; }

# 10. 借用冲突
# fn main() { let mut a:i32 = 1; let b = &a; let mut c = &mut a; }

# 11. 数组越界
# fn main() { let a = [1,2,3]; let x = a[3]; }

# 12. 元组字段越界
# fn main() { let t = (1,2); let x = t.2; }
