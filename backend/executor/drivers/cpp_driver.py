"""
C++ driver: generates one .cpp file = prelude + candidate code + generated main().

C++ has no built-in JSON parser, so instead of parsing test input at runtime we
generate each test's arguments as C++ literals (e.g. `vector<int> a0 = {2,7};`).
Results are printed back as JSON by a small set of overloaded toJson() functions.
`#line` directives make compiler errors point at the candidate's own line numbers.
"""
import json

from ..signature import RESULTS_PATH, c_char, c_string, entry_class, uses_tree

CPP_TYPES = {
    "int": "int",
    "bool": "bool",
    "string": "string",
    "int[]": "vector<int>",
    "int[][]": "vector<vector<int>>",
    "string[]": "vector<string>",
    "char[][]": "vector<vector<char>>",
    "tree": "TreeNode*",
    "void": "void",
}

PRELUDE = """#include <bits/stdc++.h>
using namespace std;
struct TreeNode {
    int val; TreeNode *left; TreeNode *right;
    TreeNode() : val(0), left(nullptr), right(nullptr) {}
    TreeNode(int x) : val(x), left(nullptr), right(nullptr) {}
    TreeNode(int x, TreeNode *left, TreeNode *right) : val(x), left(left), right(right) {}
};
#line 1 "solution.cpp"
"""

JUDGE = r"""
#line 1 "judge.cpp"
#include <sys/resource.h>
namespace judge {
FILE* out;
const long long NUL = LLONG_MIN;
using clk = chrono::steady_clock;

string esc(const string& s) {
    string r = "\"";
    for (unsigned char c : s) {
        if (c == '"') r += "\\\"";
        else if (c == '\\') r += "\\\\";
        else if (c < 0x20) { char b[8]; snprintf(b, sizeof b, "\\u%04x", c); r += b; }
        else r += (char)c;
    }
    return r + "\"";
}
string toJson(bool v) { return v ? "true" : "false"; }
string toJson(int v) { return to_string(v); }
string toJson(long v) { return to_string(v); }
string toJson(long long v) { return to_string(v); }
string toJson(unsigned v) { return to_string(v); }
string toJson(unsigned long v) { return to_string(v); }
string toJson(unsigned long long v) { return to_string(v); }
string toJson(double v) { return to_string(v); }
string toJson(char c) { return esc(string(1, c)); }
string toJson(const string& s) { return esc(s); }
string toJson(TreeNode* root) {
    vector<string> vals;
    queue<TreeNode*> q; q.push(root);
    while (!q.empty()) {
        TreeNode* n = q.front(); q.pop();
        if (!n) { vals.push_back("null"); continue; }
        if (vals.size() > 100000) throw runtime_error("returned tree is too large (cycle?)");
        vals.push_back(to_string(n->val));
        q.push(n->left); q.push(n->right);
    }
    while (!vals.empty() && vals.back() == "null") vals.pop_back();
    string r = "[";
    for (size_t i = 0; i < vals.size(); i++) { if (i) r += ","; r += vals[i]; }
    return r + "]";
}
template <typename T> string toJson(const vector<T>& v) {
    string r = "[";
    for (size_t i = 0; i < v.size(); i++) { if (i) r += ","; r += toJson((T)v[i]); }
    return r + "]";
}
TreeNode* tree(const vector<long long>& v) {
    if (v.empty() || v[0] == NUL) return nullptr;
    TreeNode* root = new TreeNode((int)v[0]);
    queue<TreeNode*> q; q.push(root);
    size_t i = 1;
    while (!q.empty() && i < v.size()) {
        TreeNode* n = q.front(); q.pop();
        if (i < v.size() && v[i] != NUL) { n->left = new TreeNode((int)v[i]); q.push(n->left); }
        i++;
        if (i < v.size() && v[i] != NUL) { n->right = new TreeNode((int)v[i]); q.push(n->right); }
        i++;
    }
    return root;
}
double since(clk::time_point t0) {
    return chrono::duration<double, milli>(clk::now() - t0).count();
}
void ok(int i, const string& actual, double ms) {
    fprintf(out, "{\"type\":\"test\",\"i\":%d,\"actual\":%s,\"ms\":%.3f}\n", i, actual.c_str(), ms);
    fflush(out);  // flush per test, so earlier results survive a later crash
}
void err(int i, const string& msg) {
    fprintf(out, "{\"type\":\"test\",\"i\":%d,\"error\":%s}\n", i, esc(msg).c_str());
    fflush(out);
}
void meta() {
    struct rusage u; getrusage(RUSAGE_SELF, &u);  // ru_maxrss: peak memory in KB
    fprintf(out, "{\"type\":\"meta\",\"memory_kb\":%ld}\n", u.ru_maxrss);
    fflush(out);
}
}  // namespace judge
"""


def literal(value, typ: str) -> str:
    """A C++ brace-initializer / literal for a JSON value of the given type."""
    if typ == "int":
        return str(int(value))
    if typ == "bool":
        return "true" if value else "false"
    if typ == "string":
        return c_string(value)
    if typ in ("int[]", "int[][]"):
        return json.dumps(value).replace("[", "{").replace("]", "}")
    if typ == "string[]":
        return "{" + ", ".join(c_string(s) for s in value) + "}"
    if typ == "char[][]":
        return "{" + ", ".join("{" + ", ".join(c_char(c) for c in row) + "}" for row in value) + "}"
    if typ == "tree":
        vals = ", ".join("judge::NUL" if v is None else str(v) for v in value)
        return f"judge::tree({{{vals}}})"
    raise ValueError(typ)


def declare(name: str, value, typ: str) -> str:
    return f"{CPP_TYPES[typ]} {name} = {literal(value, typ)};"


def _wrap(i: int, body: list[str]) -> str:
    inner = "\n".join("        " + line for line in body)
    return (
        "    try {\n"
        f"{inner}\n"
        f"    }} catch (const exception& e) {{ judge::err({i}, string(\"exception: \") + e.what()); }}\n"
        f"      catch (...) {{ judge::err({i}, \"unknown exception thrown\"); }}"
    )


def _function_test(i: int, sig: dict, inp: dict) -> str:
    body = [declare(f"a{k}", inp[p["name"]], p["type"]) for k, p in enumerate(sig["params"])]
    args = ", ".join(f"a{k}" for k in range(len(sig["params"])))
    body += [
        "Solution sol;",
        "auto t0 = judge::clk::now();",
        f"auto r = sol.{sig['function']}({args});",
        "double ms = judge::since(t0);",
        f"judge::ok({i}, judge::toJson(r), ms);",
    ]
    return _wrap(i, body)


def _design_test(i: int, sig: dict, inp: dict) -> str:
    ops, arg_lists = inp["ops"], inp["args"]
    ctor_decls = [declare(f"c{k}", v, p["type"]) for k, (v, p) in enumerate(zip(arg_lists[0], sig["constructor"], strict=True))]
    ctor_args = ", ".join(f"c{k}" for k in range(len(arg_lists[0])))
    body = ctor_decls + [
        "vector<string> outs;",
        "auto t0 = judge::clk::now();",
        f"{sig['class']} obj{'(' + ctor_args + ')' if ctor_args else ''};",
        'outs.push_back("null");',
    ]
    for op, raw in zip(ops[1:], arg_lists[1:], strict=True):
        m = sig["methods"][op]
        decls = [declare(f"x{k}", v, p["type"]) for k, (v, p) in enumerate(zip(raw, m["params"], strict=True))]
        call = f"obj.{op}({', '.join(f'x{k}' for k in range(len(raw)))})"
        if m["returns"] == "void":
            stmt = f'{call}; outs.push_back("null");'
        else:
            stmt = f"outs.push_back(judge::toJson({call}));"
        body.append("{ " + " ".join(decls + [stmt]) + " }")
    body += [
        "double ms = judge::since(t0);",
        'string joined = "[";',
        'for (size_t k = 0; k < outs.size(); k++) { if (k) joined += ","; joined += outs[k]; }',
        f'judge::ok({i}, joined + "]", ms);',
    ]
    return _wrap(i, body)


def _codec_test(i: int, inp: dict) -> str:
    body = [
        declare("a0", inp["root"], "tree"),
        "Codec codec;",
        "auto t0 = judge::clk::now();",
        "TreeNode* r = codec.deserialize(codec.serialize(a0));",
        "double ms = judge::since(t0);",
        f"judge::ok({i}, judge::toJson(r), ms);",
    ]
    return _wrap(i, body)


def build(signature: dict, code: str, tests: list[dict]) -> tuple[str, str]:
    kind = signature["kind"]
    blocks = []
    for i, t in enumerate(tests):
        if kind == "function":
            blocks.append(_function_test(i, signature, t["input"]))
        elif kind == "design":
            blocks.append(_design_test(i, signature, t["input"]))
        else:
            blocks.append(_codec_test(i, t["input"]))
    main = (
        "int main() {\n"
        f'    judge::out = fopen("{RESULTS_PATH}", "w");\n'
        + "\n".join(blocks)
        + "\n    judge::meta();\n    return 0;\n}\n"
    )
    return "main.cpp", PRELUDE + code + "\n" + JUDGE + main


# --- starter code ---

def _param_decl(p: dict) -> str:
    t = CPP_TYPES[p["type"]]
    # LeetCode convention: containers by reference, scalars/strings by value.
    return f"{t}& {p['name']}" if t.startswith("vector") else f"{t} {p['name']}"


def _params(params: list[dict]) -> str:
    return ", ".join(_param_decl(p) for p in params)


TREE_DOC = """/**
 * Definition for a binary tree node (already provided, don't redefine it):
 * struct TreeNode {
 *     int val;
 *     TreeNode *left;
 *     TreeNode *right;
 *     TreeNode(int x) : val(x), left(nullptr), right(nullptr) {}
 * };
 */
"""


def starter(signature: dict) -> str:
    kind = signature["kind"]
    cls = entry_class(signature)
    if kind == "function":
        methods = f"    {CPP_TYPES[signature['returns']]} {signature['function']}({_params(signature['params'])}) {{\n        \n    }}\n"
    elif kind == "design":
        methods = f"    {cls}({_params(signature['constructor'])}) {{\n        \n    }}\n"
        for name, m in signature["methods"].items():
            methods += f"\n    {CPP_TYPES[m['returns']]} {name}({_params(m['params'])}) {{\n        \n    }}\n"
    else:
        methods = (
            "    string serialize(TreeNode* root) {\n        \n    }\n\n"
            "    TreeNode* deserialize(string data) {\n        \n    }\n"
        )
    doc = TREE_DOC if uses_tree(signature) else ""
    return f"{doc}class {cls} {{\npublic:\n{methods}}};\n"
