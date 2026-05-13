# 实验报告与 PPT 素材

## 1. 实验目的

本实验面向类 Rust 子集语言，实现从源程序到四元式中间代码的编译前端流程。实验目标包括：设计词法分析器、递归下降语法分析器、AST 表示、静态语义分析器、符号表、类型系统和中间代码生成器，并通过 CLI 与 GUI 展示分析结果。

## 2. 需求分析

课程大作业要求编译器能够处理基础函数程序、变量声明、类型推断、可变性、控制流、函数调用、返回检查，以及引用、数组、元组等类 Rust 特性。项目需要对典型静态语义错误进行诊断，并输出稳定、可读的四元式中间代码。

## 3. 总体架构

项目采用流水线结构：

```text
source -> Lexer -> Token Stream -> Parser -> JSON-like AST
       -> SemanticAnalyzer + SymbolTable + TypeSystem -> Quadruple IR
       -> CLI / GUI Output
```

该结构清晰分离词法、语法、语义和 IR 生成逻辑，便于模块测试和课程报告展示。

## 4. 模块设计

### Lexer

`myLexer.py` 负责识别关键字、标识符、整数、运算符、分隔符和注释。采用最长匹配处理 `==`、`>=`、`<=`、`!=`、`->`、`..` 等多字符符号。

### Parser

`myParser.py` 使用递归下降方法。语句层识别函数、let、return、if、while、for、loop、break、continue 和表达式/赋值语句；表达式层按照比较、加减、乘除、一元、后缀、primary 的优先级组织。

### AST

AST 使用 JSON-like dict 表示，便于 CLI 打印、GUI 可视化和单元测试断言。典型节点包括 `FunctionDecl`、`LetStmt`、`AssignStmt`、`Binary`、`Unary`、`ArrayLiteral`、`TupleLiteral`、`IndexExpr`、`FieldExpr`、`BlockExpr`、`IfExpr`、`LoopExpr`。主要节点附带 `loc`，用于语义错误行列提示。

### SemanticAnalyzer

`semantic.py` 作为 AST Visitor，边检查语义边生成四元式。语义分析涵盖声明、初始化、类型一致性、可变性、函数调用、return、函数体尾表达式、块/if/loop 表达式、控制流、借用、数组和元组。

### SymbolTable

`symbols.py` 使用作用域栈实现 Rust 风格 shadowing。变量符号记录名称、类型、可变性、初始化状态、参数标记以及借用状态。

### TypeSystem

`typesys.py` 定义基础类型、引用类型、数组类型和元组类型。`same_type` 使用结构递归比较，保证 `[i32;3]`、`&mut i32`、`(i32,i32)` 等类型可靠检查。

### IRGenerator

`ir.py` 维护四元式列表、临时变量编号和跳转回填接口。控制流通过 `jz`、`j` 和 backpatch 生成。

### GUI / CLI

`main.py` 提供 `lex`、`parse`、`semantic`、`ir` 四种模式。`gui.py` 提供图形界面，支持快速加载 Demo，并展示词法、语法、AST、语义分析和四元式。

## 5. 语义规则说明

### mut / immutable

`let mut` 声明的变量可赋值；普通 `let` 绑定初始化后不可再次赋值。数组元素和元组字段的可变性继承根变量。

### shadowing

同一作用域内再次 `let` 同名变量会创建新的绑定，查找时使用最近的绑定。

### type inference

无显式类型的变量可由初始化表达式推断；无初始化变量可由首次赋值推断。离开作用域仍为 unknown 则报错。

### initialization check

变量读取前必须初始化。未初始化变量作为表达式使用时报告语义错误。

### function call check

函数调用检查被调函数是否存在、实参数量是否匹配、每个实参类型是否与形参一致，并生成 `param` 和 `call` 四元式。

### return check

有返回类型函数必须保证存在确定 return 路径。`if-else` 两边都 return 时可判定为 definitely return。函数体最后一个无分号表达式按尾表达式返回处理，类型必须与函数返回类型一致，并生成 `ret tail_place`。return 后代码产生 warning。

### borrow check

简化借用规则如下：多个不可变借用可共存；可变借用要求目标为 mutable 且无既有不可变/可变借用；已有可变借用时禁止再借用；只有 `&mut T` 可写入。引用变量记录 owner 与可变性，作用域退出时释放对应借用状态，用词法作用域模型近似 Rust 借用结束点。

### array check

数组字面量元素类型必须一致；显式数组类型的长度和元素类型必须与初始化一致；索引类型必须为 i32；整数字面量索引进行越界检查。

### tuple check

元组字面量形成位置类型序列；显式元组类型与初始化长度和各位置类型必须一致；字段编号必须在合法范围内。单元素元组通过 `(expr,)` / `(T,)` 与普通分组表达式/分组类型区分，尾随逗号也允许用于多元素元组。


### block expression 设计

块表达式 AST 为 `BlockExpr(statements, tail)`。Parser 在表达式 primary 位置遇到 `{` 时进入块表达式解析：前面若干项必须是普通语句或带分号表达式，最后一个无分号表达式作为 `tail`。SemanticAnalyzer 为块表达式新建作用域，顺序分析内部语句；若存在 tail，则块表达式类型和 place 等于 tail，否则类型为 unit。IR 不新增专用 op，而是复用内部语句和 tail 表达式已生成的四元式。

### if expression 设计

`IfExpr` 包含 `cond`、`then` 和 `else`。语义要求条件为 bool，表达式形式必须有 else，then/else 的结果类型必须一致。IR 复用语句级 if 的 `jz` / `j` 回填结构，但额外创建一个 result temp：then 分支和 else 分支分别把分支值赋给该 temp，表达式最终返回共同类型与该 temp。`else if` 通过 else 分支递归嵌套 `IfExpr` 实现。

### loop expression 与 break expr 设计

`BreakStmt` 扩展为可选 `expr`。普通循环中的 `break expr` 被接受但值只产生 warning 并忽略；`LoopExpr` 创建 `LoopContext(is_expr_loop=True, result_temp=...)`，每个 `break expr` 先计算表达式，再赋给 result temp，最后跳转到 loop end。LoopExpr 要求至少出现一个带值 break，且所有 break 值类型一致；裸 `break;` 在 LoopExpr 中报错。

### 尾表达式返回设计

函数体 `Block` 增加 `tail` 字段。对非 unit 返回函数，若函数体存在 tail，tail 类型必须与声明返回类型一致，并直接生成 `ret tail_place`，函数视为 definitely return；若无 return 且无合法 tail，则报告 may exit without return。

## 6. 四元式设计

### op 列表

- 基础：`func`、`endfunc`、`=`、`ret`
- 运算：`+`、`-`、`*`、`/`、`<`、`<=`、`>`、`>=`、`==`、`!=`
- 控制流：`jz`、`j`（语句控制流、if 表达式和 loop 表达式共享回填机制）
- 函数：`param`、`call`
- 引用：`&`、`&mut`、`*`、`=*`
- 数组：`array`、`[]`、`[]=`
- 元组：`tuple`、`.`、`.=`

### 表达式示例

`a + b * 2` 可生成：

```text
(*, b, 2, T1)
(+, a, T1, T2)
```

### if 示例

```text
(>, x, 0, T1)
(jz, T1, _, L_else)
...
(j, _, _, L_end)
```

### while 示例

```text
L_begin:
(>, n, 0, T1)
(jz, T1, _, L_end)
...
(j, _, _, L_begin)
```

### function call 示例

```text
(param, x, _, _)
(param, y, _, _)
(call, add, 2, T1)
```

### array 示例

```text
(array, 3, _, T1)
([]=, 1, 0, T1)
([]=, 2, 1, T1)
([]=, 3, 2, T1)
(=, T1, _, arr)
([], arr, 0, T2)
([]=, v, i, arr)
```

### tuple 示例

```text
(tuple, 2, _, T1)
(.=, a, 0, T1)
(.=, b, 1, T1)
(., tup, 0, T2)
(.=, v, 0, tup)
```

### if / loop expression 示例

```text
(>, a, 0, T1)
(jz, T1, _, L_else)
(=, 1, _, T_if)
(j, _, _, L_end)
(=, 0, _, T_if)

(=, break_value, _, T_loop)
(j, _, _, L_loop_end)
```

### reference 示例

```text
(&, a, _, T1)
(&mut, x, _, T2)
(*, p, _, T3)
(=*, 5, _, p)
```

## 7. 错误处理设计

词法和语法错误包含源码行列。Parser 为 FunctionDecl、主要语句和主要表达式节点写入 `loc`；SemanticAnalyzer 的 `error(message, node)` 在可定位节点上输出 `Semantic Error at line X, col Y: ...`，否则回退到原有语义错误格式。warning 不阻止 IR 生成。

## 8. 测试样例设计

测试分为基础回归、高级语义和表达式扩展三类。基础回归覆盖 Lexer、Parser、SemanticAnalyzer 原有功能；高级语义覆盖引用、数组、元组的正例与反例；表达式扩展覆盖单元素元组、BlockExpr、IfExpr、LoopExpr、break expr、函数体尾表达式和语义错误行列定位，并检查 IR 中出现 `&mut`、`*`、`[]`、`[]=`、`.`、`.=`、`param`、`call`、`ret`、`jz`、`j` 等关键 op。

## 9. 项目亮点

- 在不重写架构的前提下扩展引用、数组、元组、块表达式、if 表达式和 loop 表达式。
- 类型系统采用结构化对象，支持递归类型比较。
- 复杂左值统一由 `analyze_lvalue` 处理。
- 语义检查与 IR 生成同步完成，便于观察中间代码。
- CLI 与 GUI 同时可用，适合课程演示。
- 文档和示例可直接用于报告和 PPT。

## 10. 已知限制与改进方向

- 已实现课程 PDF 明确要求的块表达式、if 表达式、loop 表达式、break expr、单元素元组和函数体尾表达式。
- 借用检查采用词法作用域释放模型，未实现完整 Rust 生命周期、move 语义和非词法生命周期。
- 语义错误行列定位已覆盖主要 AST 节点，极少数内部派生错误仍可能回退到无行列格式。
- 后续可加入常量折叠、基本块划分、控制流图和进一步优化。

## 11. 截图清单建议

- GUI 初始界面。
- 词法分析结果。
- 语法分析 JSON AST。
- AST 图形树。
- 语义分析成功。
- 四元式输出。
- `examples/final_full_demo.rsx` 的 parse/semantic/ir 三模式输出。
- 变量未初始化错误。
- 不可变变量赋值错误。
- 引用错误。
- 数组越界错误。
- 元组越界错误。
- 单元测试通过截图。
