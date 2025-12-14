import re


def csharp(code):
    """
    解析C#代码，保留命名空间、类、函数签名和成员变量。
    """
    # 1. 预处理：清洗代码（只去除注释，保留字符串内容）
    def clean_code_keep_strings(src):
        comment_pattern = r'//[^\n]*|/\*[\s\S]*?\*/'
        string_pattern = r"""@"(?:""|[^"])*"|"(?:\\.|[^\\"])*"|'(?:\\.|[^\\'])*'"""
        directive_pattern = r'^\s*#.*$'
        
        pattern = f'({comment_pattern})|({string_pattern})|({directive_pattern})'
        
        def replacer(match):
            if match.group(1): return ' ' 
            if match.group(2): return match.group(2) 
            if match.group(3): return ''
            return match.group(0)

        return re.sub(pattern, replacer, src, flags=re.MULTILINE)

    cleaned_code = clean_code_keep_strings(code)

    # 2. 定义结构关键字
    structure_keywords = {'namespace', 'class', 'struct', 'interface', 'enum', 'record'}

    # 3. 辅助函数
    def should_keep_block_content(content):
        if '\n' in content: return False
        stripped = content.strip()
        if re.search(r'\b(get|set|init)\s*;', stripped): return True
        if ';' not in stripped: return True
        if len(stripped) < 50: return True
        return False

    # 4. 状态机解析 (简化版，核心逻辑保持一致)
    result = []
    buffer = []
    i = 0
    length = len(cleaned_code)
    indent_level = 0
    
    def is_structure_declaration(text_buffer):
        words = set(re.findall(r'\b\w+\b', text_buffer))
        return not words.isdisjoint(structure_keywords)

    while i < length:
        char = cleaned_code[i]
        
        if char == '"' or char == "'":
            quote_char = char
            buffer.append(char)
            i += 1
            while i < length:
                buffer.append(cleaned_code[i])
                if cleaned_code[i] == quote_char and cleaned_code[i-1] != '\\':
                    break
                i += 1
            i += 1
            continue

        if char == '{':
            current_signature = "".join(buffer).strip()
            if is_structure_declaration(current_signature):
                line = ('    ' * indent_level) + current_signature + " {"
                result.append(line)
                indent_level += 1
                buffer = []
                i += 1
            else:
                brace_content = []
                brace_depth = 1
                temp_i = i + 1
                while temp_i < length and brace_depth > 0:
                    c = cleaned_code[temp_i]
                    if c == '{': brace_depth += 1
                    elif c == '}': brace_depth -= 1
                    if brace_depth > 0: brace_content.append(c)
                    temp_i += 1
                
                raw_inner_text = "".join(brace_content)
                if should_keep_block_content(raw_inner_text):
                    if buffer and buffer[-1] != ' ': buffer.append(' ')
                    buffer.append(f"{{ {raw_inner_text} }}")
                else:
                    if buffer and buffer[-1] != ' ': buffer.append(' ')
                    buffer.append("{ ... }")
                i = temp_i 
                
                # 简单处理后续符号，防止粘连
                scan_i = i
                while scan_i < length:
                    if not cleaned_code[scan_i].isspace(): break
                    scan_i += 1
                if scan_i < length and cleaned_code[scan_i] not in (';', '=', ','):
                    line = ('    ' * indent_level) + "".join(buffer).strip()
                    result.append(line)
                    buffer = []
                
        elif char == '}':
            indent_level = max(0, indent_level - 1)
            result.append(('    ' * indent_level) + "}")
            buffer = []
            i += 1
        elif char == ';':
            stmt = "".join(buffer).strip()
            if stmt: result.append(('    ' * indent_level) + stmt + ";")
            buffer = []
            i += 1
        elif char == '\n':
            if buffer and buffer[-1] != ' ': buffer.append(' ')
            i += 1
        else:
            if char == ' ' and buffer and buffer[-1] == ' ': pass
            else: buffer.append(char)
            i += 1

    return "\n".join(result)

def python(code):
    """
    解析Python代码，只保留：
    1. import / from ... import 语句
    2. class 定义
    3. def 函数定义（并将函数体折叠为 '...'）
    4. 装饰器
    
    过滤掉：
    1. 全局变量赋值
    2. 顶层函数调用 (如 init_session())
    3. 顶层流程控制 (如 with st.sidebar:, if __name__ == ...)
    """
    lines = code.split('\n')
    result = []
    
    # 状态控制
    skipping_indent = None  # 记录正在跳过的代码块（函数体）的缩进基准
    in_signature = False    # 标记是否处于多行函数签名中 (如 def foo(\n arg):)
    sig_indent = 0          # 多行签名的起始缩进

    # 正则预编译
    p_def = re.compile(r'^\s*(async\s+)?def\b')
    p_class = re.compile(r'^\s*class\b')
    p_dec = re.compile(r'^\s*@')
    p_import = re.compile(r'^\s*(import|from)\b')

    for line in lines:
        stripped = line.strip()
        if not stripped: continue
        
        # 忽略注释
        if stripped.startswith('#'): continue
        
        raw_indent = len(line) - len(line.lstrip())
        
        # -------------------------------------------------
        # 1. 处理折叠状态 (跳过函数体)
        # -------------------------------------------------
        if skipping_indent is not None:
            # 如果当前行缩进 > 触发折叠时的缩进，说明还在函数体内部 -> 跳过
            if raw_indent > skipping_indent:
                continue
            else:
                # 缩进恢复或变小，结束跳过
                skipping_indent = None

        # -------------------------------------------------
        # 2. 处理多行函数签名 (def foo(\n a, b):)
        # -------------------------------------------------
        if in_signature:
            result.append(line)
            if stripped.endswith(':'):
                in_signature = False
                # 多行签名结束，开始折叠函数体
                result.append(" " * (sig_indent + 4) + "...")
                skipping_indent = sig_indent
            continue

        # -------------------------------------------------
        # 3. 核心筛选逻辑 (白名单模式)
        # -------------------------------------------------
        is_dec = p_dec.match(line)
        is_def = p_def.match(line)
        is_cls = p_class.match(line)
        is_imp = p_import.match(line)

        # 只有命中白名单的才保留，其他统统丢弃
        if is_dec or is_imp:
            result.append(line)
            
        elif is_cls:
            result.append(line)
            # 注意：对于 class，我们通常不折叠整个类体，否则看不到里面的方法。
            # 如果你希望类也被完全折叠，可以在这里设置 skipping_indent = raw_indent
            
        elif is_def:
            result.append(line)
            if stripped.endswith(':'):
                # 单行定义结束，插入省略号并开始跳过后续缩进内容
                result.append(" " * (raw_indent + 4) + "...")
                skipping_indent = raw_indent
            else:
                # 进入多行签名模式
                in_signature = True
                sig_indent = raw_indent
        
        else:
            # 既不是import，也不是def/class/装饰器
            # 例如：init_session(), with st.sidebar:, a = 1
            # 直接忽略，不添加到 result
            pass

    return "\n".join(result)
def others(code):
    lines = code.split('\n')
    code = "\n".join(lines[:15]) + "\n... (omitted) ..."
    return code

map_dict = {
    '.cs': csharp,
    '.py': python,
}

def parse_code_smart(code, ext):
    parser = map_dict.get(ext, others)
    return parser(code)
