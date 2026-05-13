# rust-subset-ir-generator

## 项目简介

`rust-subset-ir-generator` 是一个面向**类 Rust 语言子集**的编译原理课程项目。主项目实现了词法分析、递归下降语法分析、JSON-like AST 生成、AST 文本/图形可视化、GUI 展示、语义检查，以及基于四元式的中间代码生成。

本项目不是 C-like 编译器，也不是 LR 分析器。语义分析和中间代码生成基于当前 `myParser.py` 输出的 JSON-like AST，以 AST Visitor 风格实现。

## 当前主项目结构与完成情况

- `tokenType.py`：定义 token 枚举、关键字、符号表和 `Token` 数据结构。
- `myLexer.py`：类 Rust 子集词法分析器，支持关键字、标识符、整数、运算符、分隔符、注释和错误收集。
- `myParser.py`：递归下降 Parser，生成 JSON-like AST，不使用 LR 分析。
- `ast_visualizer.py`：把 AST 转换为可读的文本树。
- `graphical_ast_viewer.py`：图形化 AST 查看器。
- `syntax_highlight.py`：GUI 源码输入区语法高亮。
- `analyzer.py`：对外封装词法、语法、语义与 IR 分析 API。
- `semantic.py`：AST Visitor 风格语义分析与四元式生成入口。
- `symbols.py`：Rust 风格 shadowing 的符号表、函数表和作用域栈。
- `typesys.py`：最小类型系统，支持 `i32`、`bool`、`unit`，并预留引用、数组、元组扩展接口。
- `ir.py`：四元式数据结构和 IR 生成工具。
- `gui.py`：图形界面，支持词法分析、语法分析、AST 展示、语义分析与中间代码展示。
- `main.py`：CLI 入口。
- `examples/`：示例输入程序。
- `tests/`：单元测试，包括词法、语法、语义和 IR 检查。
- `reference/`：学长 C-like 项目和报告，仅作为参考资料。

## AST 节点概览

Parser 当前输出的主要 JSON-like AST 节点包括：

- 顶层与声明：`Program`、`FunctionDecl`、`Param`、`Block`、`VarDecl`、`LetStmt`
- 语句：`EmptyStmt`、`ReturnStmt`、`AssignStmt`、`ExprStmt`、`IfStmt`、`WhileStmt`、`LoopStmt`、`ForStmt`、`BreakStmt`、`ContinueStmt`
- 表达式：`IntLiteral`、`Identifier`、`Binary`、`Unary`、`Grouped`、`Call`、`ArrayLiteral`、`IndexExpr`、`TupleLiteral`

其中语义分析第一阶段严格支持 `i32` / `bool` / `unit`、变量、函数、调用、返回、赋值、表达式和控制流；引用、数组、元组等复杂结构保留为后续扩展点。

## reference/ 可借鉴与不可迁移内容

`reference/` 保存学长的 C-like 中间代码生成项目和报告。本项目可以借鉴其中的思想：

- 四元式表示形式。
- 符号表、函数表和作用域管理思想。
- 语义属性和错误收集思想。
- `if` / `while` 跳转与回填思想。
- `param` / `call` / `ret` 中间代码格式。

但以下内容不能迁移到主项目：

- 不能 import 或直接依赖 `reference/` 中的模块。
- 不能把主项目改成 C-like 语法。
- 不能把递归下降 Parser 改成 LR Parser。
- 不能复制 reference 项目的 LR 规约式语义动作作为主项目运行逻辑。

## 总体架构

```text
source
  -> Lexer
  -> Token[]
  -> Parser
  -> JSON-like AST
  -> SemanticAnalyzer
  -> SymbolTable / FunctionTable / ScopeStack
  -> IRGenerator
  -> Quadruples
  -> GUI / CLI output
```

语义分析和 IR 生成采用 AST Visitor 风格：`semantic.py` 只访问已有 AST，不重新分词、不重新解析源码，也不使用 reference 项目的 LR 规约动作。

## 支持语法

- `fn` 函数声明。
- 参数列表，例如 `fn add(mut a:i32, b:i32)`。
- `-> i32` 返回类型；无返回类型函数视为 `unit`。
- `let` / `let mut` 声明。
- 类型标注与类型推断。
- Rust 风格 shadowing：`let` 重新绑定同名变量合法。
- 赋值语句。
- `return` / `return expr`。
- 整数字面量、标识符、分组表达式。
- 算术表达式：`+ - * /`。
- 比较表达式：`< <= > >= == !=`。
- 函数调用。
- `if` / `else` / `else if`。
- `while`。
- `for i in start..end` 与 `for mut i in start..end`。
- `loop`。
- `break` / `continue`。

## 已实现语义检查

### 函数相关

- 函数不能重复定义。
- 函数调用时函数必须存在。
- 函数调用实参数量必须与形参数量一致。
- 函数调用实参类型必须与形参类型一致。
- 有返回值函数可以作为右值。
- 无返回值函数不能作为右值参与赋值、表达式或 `return`。
- `return` 表达式类型必须与函数声明返回类型一致。
- 无返回类型函数中 `return expr;` 报错。
- 有返回类型函数中 `return;` 报错。
- 有返回值函数如果可能完全没有 `return`，报错。
- `if` / `else` 两个分支都 return 时认为该路径返回。
- 只有 `if` 没有 `else` 时不认为函数必然返回。

### 变量相关

- 变量使用前必须声明。
- 变量作为右值使用前必须初始化。
- `let` 声明可以不指定类型，例如 `let mut b;`。
- 未指定类型变量在第一次赋值时推断类型。
- 离开作用域时仍无法推断类型会报错。
- 显式类型声明与初始化表达式类型不一致时报错。
- 赋值语句左右类型不一致时报错。
- 不可变变量不能二次赋值。
- `let a:i32 = 1;` 中 `a` 是不可变变量。
- `let mut a:i32 = 1;` 中 `a` 是可变变量。
- `let` 重新声明同名变量合法，属于 shadowing。
- 参数视为已声明、已初始化变量；是否可修改取决于参数是否带 `mut`。

### 表达式相关

- 整数字面量类型为 `i32`。
- `+ - * /` 两侧必须是 `i32`，结果是 `i32`。
- `< <= > >= == !=` 两侧类型必须一致，结果是 `bool`。
- `if` / `while` 条件必须是 `bool`。
- `Grouped` 继承内部表达式类型。
- `Identifier` 返回变量类型和 IR place。
- `Call` 返回函数返回类型和临时变量 place。
- 无返回值函数调用不能出现在需要值的位置。
- `ExprStmt` 允许无返回值函数调用。

### 控制流相关

- `if` / `else` / `else if` 生成条件跳转和回填后的出口跳转。
- `while` 生成条件判断、循环体、回跳和退出目标。
- `loop` 生成无限循环结构。
- `for i in start..end` 与 `for mut i in start..end` 都受支持。
- `for` 的 `start` 和 `end` 必须是 `i32`。
- `for` 循环变量是循环体内局部变量，类型为 `i32`。
- `break` 必须出现在循环体内。
- `continue` 必须出现在循环体内。
- 嵌套循环中 `break` / `continue` 只作用于最内层循环。
- 维护 `LoopContext`：`continue_target`、`break_jumps`、`continue_jumps`。

## 四元式格式

四元式统一打印为：

```text
(op, arg1, arg2, result)
```

支持的核心 op 包括：

```text
(func, name, _, _)
(endfunc, name, _, _)
(=, src, _, dst)
(+, a, b, t)
(-, a, b, t)
(*, a, b, t)
(/, a, b, t)
(<, a, b, t)
(<=, a, b, t)
(>, a, b, t)
(>=, a, b, t)
(==, a, b, t)
(!=, a, b, t)
(jz, cond, _, target)
(jnz, cond, _, target)
(j, _, _, target)
(param, arg, _, _)
(call, func, argc, ret_tmp)
(ret, value, _, _)
```

示例：

```rust
fn add(mut a:i32, mut b:i32) -> i32 {
    return a + b;
}
fn main() {
    let mut x:i32 = add(1, 2);
}
```

可能生成：

```text
0: (func, add, _, _)
1: (+, a, b, T1)
2: (ret, T1, _, _)
3: (endfunc, add, _, _)
4: (func, main, _, _)
5: (param, 1, _, _)
6: (param, 2, _, _)
7: (call, add, 2, T2)
8: (=, T2, _, x)
9: (endfunc, main, _, _)
```

## 运行方式

```bash
python main.py examples/minimum_demo.rsx --mode lex
python main.py examples/minimum_demo.rsx --mode parse --ast
python main.py examples/minimum_demo.rsx --mode semantic
python main.py examples/minimum_demo.rsx --mode ir
python gui.py
```

## 测试方式

```bash
python -m unittest discover tests
```

## 示例文件

- `examples/minimum_demo.rsx`：最小完整示例，包含函数调用、类型推断、条件、循环和返回。
- `examples/control_flow_demo.rsx`：控制流语法示例，包含 `if` / `else if` / `while` / `loop` / `for` / `break` / `continue`。
- `examples/advanced_expr_demo.rsx`：高级表达式语法展示，包含后续扩展方向中的引用、解引用、数组、索引和元组。
- `examples/semantic_positive.rsx`：语义分析正例集合。
- `examples/semantic_negative.rsx`：语义分析反例集合。

## 设计原则

- 主项目保持类 Rust 子集特色。
- Parser 保持递归下降结构，只做必要兼容性修补。
- 语义分析和四元式生成完全基于当前 JSON-like AST。
- `reference/` 仅用于学习和报告参考，不成为运行依赖。
- 不引入复杂第三方依赖，便于课程展示和截图。
