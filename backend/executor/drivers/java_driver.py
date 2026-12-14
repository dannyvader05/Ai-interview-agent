"""
Java driver: generates one .java file = candidate code + TreeNode + Judge + Main.

Like the C++ driver, test inputs become Java literals (`int[] a0 = new int[]{2,7};`).
The file is named after the candidate's class (Solution.java, LRUCache.java...),
so it compiles whether or not they wrote `public class`.

Line numbers: our imports go on the SAME line as the candidate's first line, so
javac errors and stack traces point at the line numbers the candidate sees.
"""
import json

from ..signature import RESULTS_PATH, c_char, c_string, entry_class, uses_tree

JAVA_TYPES = {
    "int": "int",
    "bool": "boolean",
    "string": "String",
    "int[]": "int[]",
    "int[][]": "int[][]",
    "string[]": "String[]",
    "char[][]": "char[][]",
    "tree": "TreeNode",
    "void": "void",
}

IMPORTS = "import java.util.*; import java.util.stream.*; import java.io.*; "

SUPPORT = r"""
class TreeNode {
    int val; TreeNode left; TreeNode right;
    TreeNode() {}
    TreeNode(int val) { this.val = val; }
    TreeNode(int val, TreeNode left, TreeNode right) { this.val = val; this.left = left; this.right = right; }
}

class Judge {
    static PrintStream out;
    static String file;

    static String esc(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"') b.append("\\\"");
            else if (c == '\\') b.append("\\\\");
            else if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
            else b.append(c);
        }
        return b.append('"').toString();
    }

    // One toJson for everything: the candidate may return int[] or List<Integer>,
    // so we dispatch on the runtime type instead of the declared one.
    static String toJson(Object o) {
        if (o == null) return "null";
        if (o instanceof Boolean || o instanceof Integer || o instanceof Long || o instanceof Short || o instanceof Byte) return o.toString();
        if (o instanceof Double || o instanceof Float) return o.toString();
        if (o instanceof Character || o instanceof String) return esc(o.toString());
        if (o instanceof TreeNode) return treeJson((TreeNode) o);
        if (o instanceof int[]) return toJson(Arrays.stream((int[]) o).boxed().toArray());
        if (o instanceof long[]) return toJson(Arrays.stream((long[]) o).boxed().toArray());
        if (o instanceof double[]) return toJson(Arrays.stream((double[]) o).boxed().toArray());
        if (o instanceof boolean[]) { boolean[] a = (boolean[]) o; Object[] x = new Object[a.length]; for (int i = 0; i < a.length; i++) x[i] = a[i]; return toJson(x); }
        if (o instanceof char[]) { char[] a = (char[]) o; Object[] x = new Object[a.length]; for (int i = 0; i < a.length; i++) x[i] = a[i]; return toJson(x); }
        if (o instanceof Object[]) { StringJoiner j = new StringJoiner(",", "[", "]"); for (Object e : (Object[]) o) j.add(toJson(e)); return j.toString(); }
        if (o instanceof Iterable) { StringJoiner j = new StringJoiner(",", "[", "]"); for (Object e : (Iterable<?>) o) j.add(toJson(e)); return j.toString(); }
        return esc(o.toString());
    }

    static String treeJson(TreeNode root) {
        List<String> vals = new ArrayList<>();
        List<TreeNode> level = new ArrayList<>();
        level.add(root);
        int idx = 0;
        while (idx < level.size()) {
            TreeNode n = level.get(idx++);
            if (n == null) { vals.add("null"); continue; }
            if (vals.size() > 100000) throw new RuntimeException("returned tree is too large (cycle?)");
            vals.add(Integer.toString(n.val));
            level.add(n.left); level.add(n.right);
        }
        while (!vals.isEmpty() && vals.get(vals.size() - 1).equals("null")) vals.remove(vals.size() - 1);
        return "[" + String.join(",", vals) + "]";
    }

    static TreeNode tree(Integer[] v) {
        if (v.length == 0 || v[0] == null) return null;
        TreeNode root = new TreeNode(v[0]);
        Deque<TreeNode> q = new ArrayDeque<>();
        q.add(root);
        int i = 1;
        while (!q.isEmpty() && i < v.length) {
            TreeNode n = q.poll();
            if (i < v.length && v[i] != null) { n.left = new TreeNode(v[i]); q.add(n.left); }
            i++;
            if (i < v.length && v[i] != null) { n.right = new TreeNode(v[i]); q.add(n.right); }
            i++;
        }
        return root;
    }

    static void ok(int i, String actual, double ms) {
        out.println("{\"type\":\"test\",\"i\":" + i + ",\"actual\":" + actual + ",\"ms\":" + String.format(Locale.ROOT, "%.3f", ms) + "}");
    }

    static void err(int i, Throwable t) {
        String where = "";
        for (StackTraceElement f : t.getStackTrace()) {
            if (file.equals(f.getFileName())) { where = " (line " + f.getLineNumber() + ")"; break; }
        }
        out.println("{\"type\":\"test\",\"i\":" + i + ",\"error\":" + esc(t.toString() + where) + "}");
    }

    static void meta() {
        long kb = 0;  // VmHWM = peak resident memory of this process (includes the JVM itself)
        try (BufferedReader r = new BufferedReader(new FileReader("/proc/self/status"))) {
            for (String line; (line = r.readLine()) != null; )
                if (line.startsWith("VmHWM:")) kb = Long.parseLong(line.replaceAll("[^0-9]", ""));
        } catch (IOException e) { }
        out.println("{\"type\":\"meta\",\"memory_kb\":" + kb + "}");
    }
}
"""


def literal(value, typ: str) -> str:
    if typ == "int":
        return str(int(value))
    if typ == "bool":
        return "true" if value else "false"
    if typ == "string":
        return c_string(value)
    if typ in ("int[]", "int[][]"):
        return f"new {typ}" + json.dumps(value).replace("[", "{").replace("]", "}")
    if typ == "string[]":
        return "new String[]{" + ", ".join(c_string(s) for s in value) + "}"
    if typ == "char[][]":
        rows = ", ".join("{" + ", ".join(c_char(c) for c in row) + "}" for row in value)
        return "new char[][]{" + rows + "}"
    if typ == "tree":
        vals = ", ".join("null" if v is None else str(v) for v in value)
        return f"Judge.tree(new Integer[]{{{vals}}})"
    raise ValueError(typ)


def declare(name: str, value, typ: str) -> str:
    return f"{JAVA_TYPES[typ]} {name} = {literal(value, typ)};"


def to_json(expr: str, typ: str) -> str:
    # A null TreeNode must serialize as [] (empty tree), not null, and a null
    # Object carries no type, so trees get their own serializer.
    return f"Judge.treeJson((TreeNode) {expr})" if typ == "tree" else f"Judge.toJson({expr})"


def _wrap(i: int, body: list[str]) -> str:
    inner = "\n".join("            " + line for line in body)
    # Throwable (not Exception) so StackOverflowError / OutOfMemoryError are reported per test.
    return f"        try {{\n{inner}\n        }} catch (Throwable e) {{ Judge.err({i}, e); }}"


def _function_test(i: int, sig: dict, inp: dict) -> str:
    body = [declare(f"a{k}", inp[p["name"]], p["type"]) for k, p in enumerate(sig["params"])]
    args = ", ".join(f"a{k}" for k in range(len(sig["params"])))
    body += [
        "Solution sol = new Solution();",
        "long t0 = System.nanoTime();",
        f"Object r = sol.{sig['function']}({args});",
        "double ms = (System.nanoTime() - t0) / 1e6;",
        f"Judge.ok({i}, {to_json('r', sig['returns'])}, ms);",
    ]
    return _wrap(i, body)


def _design_test(i: int, sig: dict, inp: dict) -> str:
    ops, arg_lists = inp["ops"], inp["args"]
    cls = sig["class"]
    body = [declare(f"c{k}", v, p["type"]) for k, (v, p) in enumerate(zip(arg_lists[0], sig["constructor"], strict=True))]
    ctor_args = ", ".join(f"c{k}" for k in range(len(arg_lists[0])))
    body += [
        "List<String> outs = new ArrayList<>();",
        "long t0 = System.nanoTime();",
        f"{cls} obj = new {cls}({ctor_args});",
        'outs.add("null");',
    ]
    for op, raw in zip(ops[1:], arg_lists[1:], strict=True):
        m = sig["methods"][op]
        decls = [declare(f"x{k}", v, p["type"]) for k, (v, p) in enumerate(zip(raw, m["params"], strict=True))]
        call = f"obj.{op}({', '.join(f'x{k}' for k in range(len(raw)))})"
        stmt = f'{call}; outs.add("null");' if m["returns"] == "void" else f"outs.add({to_json(call, m['returns'])});"
        body.append("{ " + " ".join(decls + [stmt]) + " }")
    body += [
        "double ms = (System.nanoTime() - t0) / 1e6;",
        f'Judge.ok({i}, "[" + String.join(",", outs) + "]", ms);',
    ]
    return _wrap(i, body)


def _codec_test(i: int, inp: dict) -> str:
    body = [
        declare("a0", inp["root"], "tree"),
        "Codec codec = new Codec();",
        "long t0 = System.nanoTime();",
        "TreeNode r = codec.deserialize(codec.serialize(a0));",
        "double ms = (System.nanoTime() - t0) / 1e6;",
        f"Judge.ok({i}, Judge.treeJson(r), ms);",
    ]
    return _wrap(i, body)


def build(signature: dict, code: str, tests: list[dict]) -> tuple[str, str]:
    filename = f"{entry_class(signature)}.java"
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
        "\nclass Main {\n"
        "    public static void main(String[] args) throws Exception {\n"
        f'        Judge.out = new PrintStream(new FileOutputStream("{RESULTS_PATH}"), true);\n'
        f'        Judge.file = "{filename}";\n'
        + "\n".join(blocks)
        + "\n        Judge.meta();\n    }\n}\n"
    )
    return filename, IMPORTS + code + "\n" + SUPPORT + main


# --- starter code ---

def _params(params: list[dict]) -> str:
    return ", ".join(f"{JAVA_TYPES[p['type']]} {p['name']}" for p in params)


TREE_DOC = """/**
 * Definition for a binary tree node (already provided, don't redefine it):
 * class TreeNode {
 *     int val;
 *     TreeNode left;
 *     TreeNode right;
 *     TreeNode(int val) { this.val = val; }
 * }
 */
"""


def starter(signature: dict) -> str:
    kind = signature["kind"]
    cls = entry_class(signature)
    if kind == "function":
        ret = signature.get("java_returns") or JAVA_TYPES[signature["returns"]]
        methods = f"    public {ret} {signature['function']}({_params(signature['params'])}) {{\n        \n    }}\n"
    elif kind == "design":
        methods = f"    public {cls}({_params(signature['constructor'])}) {{\n        \n    }}\n"
        for name, m in signature["methods"].items():
            methods += f"\n    public {JAVA_TYPES[m['returns']]} {name}({_params(m['params'])}) {{\n        \n    }}\n"
    else:
        methods = (
            "    public String serialize(TreeNode root) {\n        \n    }\n\n"
            "    public TreeNode deserialize(String data) {\n        \n    }\n"
        )
    doc = TREE_DOC if uses_tree(signature) else ""
    return f"import java.util.*;\n\n{doc}class {cls} {{\n{methods}}}\n"
