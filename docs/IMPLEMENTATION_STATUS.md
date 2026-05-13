# 实现状态对照表

| 作业要求 | 当前实现 | 状态 | 对应文件/测试 |
|---|---|---|---|
| 基础函数程序 | 支持 `fn name(...) { ... }` 程序结构。 | 完成 | `myParser.py`, `semantic.py`, `tests/test_compiler.py` |
| return | 支持裸 `return;` 和 `return expr;`，生成 `ret`。 | 完成 | `semantic.py`, `tests/test_compiler.py` |
| 函数输入参数 | 支持参数列表、参数 mut 标记、参数类型检查。 | 完成 | `myParser.py`, `semantic.py` |
| 函数返回类型 | 支持 `-> i32` 及返回路径检查。 | 完成 | `myParser.py`, `semantic.py` |
| let 声明 | 支持 `let a:T;` 和 `let a:T = expr;`。 | 完成 | `myParser.py`, `semantic.py` |
| let mut | 支持可变变量声明与赋值。 | 完成 | `myParser.py`, `semantic.py` |
| 类型推断 | 支持初始化推断和首次赋值推断。 | 完成 | `semantic.py`, `tests/test_compiler.py` |
| shadowing | 作用域内同名 let 以栈式绑定 shadow。 | 完成 | `symbols.py`, `semantic.py` |
| 赋值 | 支持标识符、解引用、数组元素、元组字段复杂左值。 | 完成 | `myParser.py`, `semantic.py`, `tests/test_semantic_advanced.py` |
| 变量未声明检查 | 未声明变量使用和赋值时报错。 | 完成 | `semantic.py`, `tests/test_compiler.py` |
| 变量未初始化检查 | 读取未初始化变量时报错。 | 完成 | `semantic.py`, `tests/test_compiler.py` |
| 不可变变量检查 | 不可变变量及其数组/元组元素不可赋值。 | 完成 | `semantic.py`, `tests/test_semantic_advanced.py` |
| 表达式 | 支持字面量、标识符、分组、一元、二元、调用、聚合表达式。 | 完成 | `myParser.py`, `semantic.py` |
| 比较运算 | 支持 `< <= > >= == !=`，结果为内部 bool。 | 完成 | `semantic.py` |
| 函数调用 | 检查函数存在、参数个数、参数类型，生成 `param/call`。 | 完成 | `semantic.py`, `tests/test_compiler.py` |
| if / else / else if | 支持语句级条件分支与跳转四元式。 | 完成 | `myParser.py`, `semantic.py` |
| while | 支持 while 条件、循环体、break/continue 回填。 | 完成 | `semantic.py` |
| for | 支持 `for [mut] i in start..end` 简化范围循环。 | 简化完成 | `myParser.py`, `semantic.py` |
| loop | 支持无限循环语句、`loop` 表达式、`break;` / `break expr;` / `continue;`。 | 完成 | `myParser.py`, `semantic.py`, `tests/test_expression_extensions.py` |
| break / continue | 仅允许循环内使用；`break expr` 为 loop 表达式提供值并检查类型一致。 | 完成 | `semantic.py`, `tests/test_expression_extensions.py` |
| 引用 `&` | 支持不可变借用，检查与可变借用冲突。 | 完成 | `typesys.py`, `semantic.py`, `tests/test_semantic_advanced.py` |
| 可变引用 `&mut` | 支持可变借用，要求 mutable 且无既有借用。 | 完成 | `typesys.py`, `semantic.py`, `tests/test_semantic_advanced.py` |
| 解引用 `*` | 支持引用读取和 `&mut` 写入，非引用报错。 | 完成 | `semantic.py`, `tests/test_semantic_advanced.py` |
| 数组类型 | 支持 `[T;n]` 和嵌套数组类型。 | 完成 | `myParser.py`, `typesys.py` |
| 数组字面量 | 支持 `[e1,e2,...]`，检查元素类型一致。 | 完成 | `semantic.py`, `tests/test_semantic_advanced.py` |
| 数组索引 | 支持 `a[i]` 和多维 `a[0][1]`，检查索引类型和常量越界。 | 完成 | `myParser.py`, `semantic.py` |
| 数组元素赋值 | 支持 `a[i] = v`，检查根左值可变性。 | 完成 | `semantic.py`, `tests/test_semantic_advanced.py` |
| 元组类型 | 支持 `()`、`(T,)` 和 `(T1,T2,...)`。 | 完成 | `myParser.py`, `typesys.py`, `tests/test_expression_extensions.py` |
| 元组字面量 | 支持 `()`、`(e,)` 和 `(e1,e2,...)`，形成 TupleType。 | 完成 | `myParser.py`, `semantic.py`, `tests/test_expression_extensions.py` |
| 元组索引 | 支持 `t.0`、`t.0.1`，检查范围。 | 完成 | `myParser.py`, `semantic.py` |
| 元组元素赋值 | 支持 `t.0 = v`，检查根左值可变性。 | 完成 | `semantic.py`, `tests/test_semantic_advanced.py` |
| 四元式中间代码 | 生成赋值、算术、比较、跳转、调用、返回、引用、数组、元组四元式。 | 完成 | `ir.py`, `semantic.py` |
| 静态语义错误诊断 | 错误包含语义对象、expected/actual 或规则说明；主要 AST 节点携带 loc 后可输出行列。 | 完成 | `myParser.py`, `semantic.py`, tests |
| GUI 展示 | GUI 可展示高级语义成功四元式和失败错误，Demo 增加综合样例。 | 完成 | `gui.py` |
| CLI 展示 | 支持 `--mode lex/parse/semantic/ir`。 | 完成 | `main.py` |
| 测试样例 | 单元测试覆盖基础回归、引用、数组、元组、表达式扩展和 IR op。 | 完成 | `tests/test_compiler.py`, `tests/test_semantic_advanced.py`, `tests/test_expression_extensions.py` |
| reference 参考说明 | README 明确 `reference/` 仅作参考，不参与运行。 | 完成 | `README.md` |
| 函数表达式块 | 支持 `{ stmt; expr }` 和无尾表达式 unit 块；块内部创建新作用域。 | 完成 | `myParser.py`, `semantic.py`, `tests/test_expression_extensions.py` |
| if 表达式 | 支持 `if cond { expr } else { expr }` 和 `else if` 表达式，检查 bool 条件和分支类型。 | 完成 | `myParser.py`, `semantic.py`, `tests/test_expression_extensions.py` |
| loop 表达式 | 支持 `let x = loop { break expr; };`，检查至少一个 break 值且类型一致。 | 完成 | `myParser.py`, `semantic.py`, `tests/test_expression_extensions.py` |
| 精确源码行列语义定位 | Function/stmt/主要表达式节点携带 `loc`，`SemanticAnalyzer.error(message, node)` 可输出行列；未覆盖极少数派生内部对象。 | 简化完成 | `myParser.py`, `semantic.py`, `tests/test_expression_extensions.py` |

当前已完成主体要求：mut / shadowing / 类型推断 / 引用 / 数组 / 单元素与多元素元组 / 控制流 / 块表达式 / if 表达式 / loop 表达式 / break expr / 函数体尾表达式 / 四元式。剩余限制主要是完整 Rust 生命周期、move 语义、非词法生命周期和进一步 IR 优化，这些超出课程项目范围。
