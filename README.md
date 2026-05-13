# rust-subset-ir-generator

面向“同济大学编译原理大作业 2：类 Rust 中间代码生成器”的教学型编译前端项目。项目在保留递归下降 Parser、JSON-like AST、SemanticAnalyzer、SymbolTable/FunctionTable/ScopeStack 与 IRGenerator 架构的基础上，完成类 Rust 子集的词法分析、语法分析、静态语义分析、AST 可视化和四元式中间代码生成。

> `reference/` 目录仅作为题目参考资料和对照材料，不被运行时代码 import，也不参与测试。

## 总体架构

```text
源程序 .rsx
  │
  ▼
myLexer.py ──Token──▶ myParser.py ──JSON-like AST──▶ semantic.py
  │                    │                              │
  │                    ├── ast_visualizer.py           ├── symbols.py
  │                    └── graphical_ast_viewer.py     ├── typesys.py
  │                                                   └── ir.py
  │
  ├── main.py：CLI lex / parse / semantic / ir
  └── gui.py：图形界面，展示词法、语法、AST、语义与四元式
```

## 主模块说明

| 模块 | 职责 |
|---|---|
| `tokenType.py` | 定义 TokenKind、关键字、符号表和 Token 结构。 |
| `myLexer.py` | 扫描标识符、整数、关键字、运算符、分隔符和注释，输出 Token 流。 |
| `myParser.py` | 递归下降语法分析，生成 JSON-like AST。 |
| `typesys.py` | 结构化类型系统：基础类型、引用类型、数组类型、元组类型及类型比较工具。 |
| `symbols.py` | 变量符号、函数符号、作用域栈，并记录借用状态。 |
| `semantic.py` | 静态语义检查与四元式生成。 |
| `ir.py` | 四元式结构、临时变量、跳转回填和格式化输出。 |
| `analyzer.py` | 封装 lex / parse / semantic / ir 的统一接口。 |
| `main.py` | 命令行入口。 |
| `gui.py` | Tkinter GUI，支持 Demo 加载与结果展示。 |

## 支持语法清单

- 函数：`fn name(params) { ... }`、函数参数、`-> i32` 返回类型。
- 变量：`let`、`let mut`、显式类型、无初始化声明、类型推断、shadowing。
- 表达式：整数、标识符、括号、算术运算 `+ - * /`、比较运算 `< <= > >= == !=`、函数调用。
- 控制流：`if / else / else if`、`while`、`for i in a..b`、`loop`、`break`、`continue`、`return`。
- 引用与解引用：`&expr`、`&mut expr`、`*expr`。
- 数组：数组类型 `[T;n]`、数组字面量 `[1,2,3]`、多维数组、索引读取 `a[i]`、元素赋值 `a[i] = v`。
- 元组：元组类型 `(T1,T2)`、空元组类型 `()`、元组字面量 `(1,2)`、字段读取 `t.0`、字段赋值 `t.0 = v`。
- 复杂左值：标识符、解引用、数组索引链、元组字段链，例如 `*p = 1`、`a[0][1] = 2`、`t.0.1 = 3`。

## 支持语义检查清单

- 变量必须先声明再使用。
- 变量读取前必须初始化。
- 不可变变量不能二次赋值。
- `let mut` 变量、可变数组元素、可变元组字段可赋值。
- 显式类型与初始化表达式类型必须一致。
- 未显式类型变量可根据初始化或首次赋值推断。
- shadowing 按 Rust 风格在当前作用域压入新绑定。
- 函数调用检查函数是否存在、参数个数、参数类型。
- `return` 检查返回类型；有返回类型函数需要确定 return 路径，`if-else` 双分支 return 可判定为 definitely return。
- `return` 后继续出现语句会产生 unreachable code warning。
- `if` / `while` 条件必须为内部 bool 类型。
- `for` 范围上下界必须为 i32。
- `break` / `continue` 只能出现在循环内。
- 借用规则简化实现：
  - `&T` 允许多个不可变借用；已有可变借用时禁止创建不可变借用。
  - `&mut T` 只能从 mutable 左值创建；已有不可变或可变借用时禁止创建可变借用。
  - 只有 `&mut T` 可通过 `*p = v` 写入，`&T` 禁止写入。
  - 非引用类型禁止解引用。
- 数组规则：元素类型一致，显式数组长度与初始化长度一致，索引类型为 i32，整数字面量索引做静态越界检查。
- 元组规则：显式元组长度和各位置类型一致，字段编号必须在范围内，非元组禁止字段访问。

## 类型系统

`typesys.py` 支持以下类型：

- 基础类型：`i32`、`bool`、`unit`、`unknown`。
- 引用类型：`&T`、`&mut T`。
- 数组类型：`[T;n]`。
- 元组类型：`()`、`(T1,T2,...)`。

`same_type(left, right)` 对引用、数组、元组执行递归结构比较；`unknown` 仅用于待推断状态，不与其他类型相等。

## 四元式格式说明

四元式统一格式为：

```text
(op, arg1, arg2, result)
```

常用 op：

| op | 含义 | 示例 |
|---|---|---|
| `func` / `endfunc` | 函数开始 / 结束 | `(func, main, _, _)` |
| `=` | 赋值 | `(=, T1, _, x)` |
| `+ - * /` | 算术运算 | `(+, a, b, T1)` |
| `< <= > >= == !=` | 比较运算，结果为 bool | `(>, x, 0, T2)` |
| `jz` | 条件假跳转 | `(jz, T2, _, 10)` |
| `j` | 无条件跳转 | `(j, _, _, 3)` |
| `param` | 实参传递 | `(param, x, _, _)` |
| `call` | 函数调用 | `(call, add, 2, T3)` |
| `ret` | 返回 | `(ret, T3, _, _)` |
| `&` / `&mut` | 创建不可变 / 可变引用 | `(&mut, x, _, T4)` |
| `*` | 通过引用读取 | `(*, p, _, T5)` |
| `=*` | 通过引用写入 | `(=*, 5, _, p)` |
| `array` | 创建数组临时值 | `(array, 3, _, T6)` |
| `[]` | 数组读取 | `([], arr, 0, T7)` |
| `[]=` | 数组写入或初始化元素 | `([]=, v, i, arr)` |
| `tuple` | 创建元组临时值 | `(tuple, 2, _, T8)` |
| `.` | 元组字段读取 | `(., tup, 0, T9)` |
| `.=` | 元组字段写入或初始化字段 | `(.=, v, 0, tup)` |

## 引用、数组、元组实现说明

- Parser 不改为 LR，而是在现有递归下降表达式层级中扩展类型语法、`&mut` 一元表达式、数组索引、元组字段和复杂赋值目标。
- SemanticAnalyzer 使用 `analyze_lvalue` 统一处理标识符、`*p`、`a[i]`、`t.0` 等左值，返回类型、可变性、根符号和 IR 位置。
- Symbol 记录 `immut_borrows`、`mut_borrowed`、`owner`、`ref_mutable`，用于简化借用检查。
- 数组和元组字面量会先生成临时聚合值，再生成元素/字段初始化四元式，最后赋值给变量。

## 已知限制

- 当前实现的函数体 block 仍作为语句块处理，尚未实现 `{ ... expr }` 块表达式。
- 当前支持 `if / else` 语句，尚未实现 `if` 表达式 `let x = if cond { 1 } else { 0 };`。
- 当前支持 `loop` 语句、`break;`、`continue;`，尚未实现 `loop` 表达式和 `break expr;`。
- 当前语义错误定位到变量、函数、操作符、数组/元组索引等语义对象；AST 尚未贯穿精确源码行列，因此语义错误暂不显示精确行列。
- 借用检查为课程项目级简化：不实现完整 Rust 生命周期和借用结束点分析，借用状态在符号所在作用域内保守有效。

## 运行方式

```bash
python main.py examples/minimum_demo.rsx --mode lex
python main.py examples/minimum_demo.rsx --mode parse --ast
python main.py examples/advanced_semantic_demo.rsx --mode semantic
python main.py examples/advanced_semantic_demo.rsx --mode ir
python gui.py
```

CLI 支持模式：`lex`、`parse`、`semantic`、`ir`。

## 测试方式

```bash
python -m unittest discover tests
```

测试覆盖基础回归、引用正反例、数组正反例、元组正反例，以及四元式关键 op 检查。

## 示例文件

- `examples/minimum_demo.rsx`：最小完整示例，适合展示基础流程。
- `examples/control_flow_demo.rsx`：控制流示例。
- `examples/advanced_expr_demo.rsx`：表达式语法展示。
- `examples/semantic_positive.rsx`：综合语义正例，包含函数、return、shadowing、类型推断、控制流、引用、数组和元组。
- `examples/semantic_negative.rsx`：反例素材集合，以注释分块展示典型语义错误。
- `examples/advanced_semantic_demo.rsx`：推荐用于课程报告截图的综合正例，可展示语义分析成功和四元式输出。

## 总体检查报告

1. 已支持语法：函数、参数、返回类型、let/let mut、赋值、表达式、函数调用、if/else/else-if、while、for、loop、break/continue、引用、数组、元组和复杂左值。
2. 已支持语义检查：声明/初始化、不可变赋值、类型推断、shadowing、函数调用、return 路径、条件类型、循环控制、借用/解引用、数组和元组规则。
3. 原缺失要求：引用/借用/解引用语义、数组/元组结构化类型、复杂左值、聚合类型 IR、系统化高级测试和报告素材。
4. 本轮补充：类型系统、Parser、SemanticAnalyzer、IR、GUI Demo、examples、README、`docs/IMPLEMENTATION_STATUS.md`、`docs/REPORT_MATERIAL.md` 和高级测试。
5. 合理简化：块表达式、if 表达式、loop 表达式与精确源码行列语义定位暂列为扩展方向；借用检查采用作用域内保守模型。
