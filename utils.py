import os
import json
import uuid
import streamlit as st
import time
import shutil

DATA_DIR = "data"

# ==================== 文件操作 ====================
@st.cache_data(ttl=10, show_spinner=False)
def scan_files(folder, whitelist_str, blacklist_str):
    if not folder or not os.path.exists(folder):
        return []
    
    whitelist = [x.strip() for x in whitelist_str.split(',') if x.strip()]
    blacklist_folders = [x.strip() for x in blacklist_str.split(',') if x.strip()]
    found_files = []
    
    try:
        for root, dirs, files_in_dir in os.walk(folder):
            # 原地修改 dirs 以跳过黑名单目录，提高效率
            dirs[:] = [d for d in dirs if d not in blacklist_folders]
            
            for file in files_in_dir:
                _, ext = os.path.splitext(file)
                if ext in whitelist:
                    rel_path = os.path.relpath(os.path.join(root, file), folder)
                    found_files.append(rel_path)
    except Exception:
        pass
        
    return found_files

def ensure_data_dir():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

def load_file_list():
    ensure_data_dir()
    return [f for f in os.listdir(DATA_DIR) if f.endswith('.json')]

def load_config(filename):
    path = os.path.join(DATA_DIR, filename)
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # 简单迁移逻辑：检查是否需要转换结构
        for block in data:
            if block['type'] == 'text':
                # 如果是旧结构：variants 是字符串列表
                if block['variants'] and isinstance(block['variants'][0], str):
                    old_vars = block['variants']
                    old_titles = block.get('variant_titles', [""] * len(old_vars))
                    
                    # 补齐 titles 长度
                    while len(old_titles) < len(old_vars):
                        old_titles.append("")
                        
                    # 合并为新结构
                    new_variants = []
                    for i, content in enumerate(old_vars):
                        new_variants.append({
                            "content": content,
                            "title": old_titles[i]
                        })
                    block['variants'] = new_variants
                    # 清理旧字段
                    if 'variant_titles' in block:
                        del block['variant_titles']
        return data
    return []

def save_config(filename, data):
    ensure_data_dir()
    path = os.path.join(DATA_DIR, filename)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_file_content(path):
    for enc in ['utf-8', 'gbk', 'latin-1']:
        try:
            with open(path, 'r', encoding=enc) as f:
                return f.read()
        except:
            continue
    return "Error reading file"

def rename_config(old_filename, new_filename):
    """重命名配置文件"""
    ensure_data_dir()
    old_path = os.path.join(DATA_DIR, old_filename)
    new_path = os.path.join(DATA_DIR, new_filename)
    if os.path.exists(old_path) and not os.path.exists(new_path):
        os.rename(old_path, new_path)
        return True
    return False

def duplicate_config(src_filename, new_filename):
    """创建配置文件副本"""
    ensure_data_dir()
    src_path = os.path.join(DATA_DIR, src_filename)
    dst_path = os.path.join(DATA_DIR, new_filename)
    if os.path.exists(src_path) and not os.path.exists(dst_path):
        shutil.copy2(src_path, dst_path)
        return True
    return False

def delete_config(filename):
    """删除配置文件"""
    ensure_data_dir()
    path = os.path.join(DATA_DIR, filename)
    if os.path.exists(path):
        os.remove(path)
        return True
    return False

def save_current_data():
    """立即将 session_state 中的 blocks 保存到当前文件，并重置标记"""
    if 'current_file' in st.session_state and 'blocks' in st.session_state:
        save_config(st.session_state.current_file, st.session_state.blocks)
        # 更新状态
        st.session_state.last_save_time = time.time()
        st.session_state.needs_save = False # 重置标记

# ==================== 状态管理 ====================

# 增加自动保存的时间戳和快照记录
def init_session():
    if 'blocks' not in st.session_state:
        st.session_state.blocks = []
    if 'current_file' not in st.session_state:
        st.session_state.current_file = "default.json"
    
    # 初始化脏数据标记
    if 'needs_save' not in st.session_state:
        st.session_state.needs_save = False
    
    # 结果框高度配置
    if 'result_height' not in st.session_state:
        st.session_state.result_height = 600

def mark_changed():
    """标记当前状态为已修改（脏数据），等待自动保存"""
    st.session_state.needs_save = True

def add_text_block():
    st.session_state.blocks.append({
        "id": str(uuid.uuid4()),
        "type": "text",
        "variants": [{"content": "在此输入Prompt...", "title": ""}],
        "active_idx": 0,
        "height": 150,
        "enabled": True
    })
    mark_changed()

def add_file_block():
    st.session_state.blocks.append({
        "id": str(uuid.uuid4()),
        "type": "file",
        "folder": "",
        "whitelist": ".cs",
        "blacklist": "bin, obj, .git",
        "file_settings": {},
        "enabled": True
    })
    mark_changed()

def add_new_variant(block_idx):
    block = st.session_state.blocks[block_idx]
    current_idx = block.get('active_idx', 0)
    
    # 获取当前变体作为模板
    current_variant = block['variants'][current_idx]
    
    # 继承内容和标题
    new_item = {
        "content": current_variant.get('content', ''),
        "title": current_variant.get('title', '')
    }
    
    block['variants'].append(new_item)
    block['active_idx'] = len(block['variants']) - 1
    mark_changed()

def set_active_variant(block_idx, var_idx):
    st.session_state.blocks[block_idx]['active_idx'] = var_idx
    mark_changed()
            
def move_block(index, direction):
    blocks = st.session_state.blocks
    if direction == -1 and index > 0:
        blocks[index], blocks[index-1] = blocks[index-1], blocks[index]
        mark_changed()
    elif direction == 1 and index < len(blocks) - 1:
        blocks[index], blocks[index+1] = blocks[index+1], blocks[index]
        mark_changed()

def cycle_variant(block_idx, direction):
    block = st.session_state.blocks[block_idx]
    count = len(block['variants'])
    current = block.get('active_idx', 0)
    
    if direction == 1: 
        if current < count - 1:
            block['active_idx'] += 1
        else:
            # 复制当前变体
            current_variant = block['variants'][current]
            new_item = {
                "content": current_variant.get('content', ''),
                "title": current_variant.get('title', '')
            }
            block['variants'].append(new_item)
            block['active_idx'] = count 
    elif direction == -1: 
        if current > 0:
            block['active_idx'] -= 1

            
def handle_smart_delete(index):
    block = st.session_state.blocks[index]
    block_id = block['id']
    
    # 1. 清理 Session State 中与当前 Block 相关的 Key，必须在修改 blocks 数据之前清理旧的 widget 状态
    keys_to_clear = [k for k in st.session_state.keys() if block_id in k]
    for k in keys_to_clear:
        del st.session_state[k]

    if block['type'] == 'text':
        # 如果是文本块且有多个变体，只删除当前变体
        if len(block['variants']) > 1:
            current_idx = block.get('active_idx', 0)
            block['variants'].pop(current_idx)
            
            # 调整 active_idx 防止越界
            if current_idx > 0:
                block['active_idx'] = current_idx - 1
            else:
                block['active_idx'] = 0
            
            # 重置 Block ID
            # 当删除变体导致列表索引前移时（如 index 1 -> 0），为了防止 Streamlit 复用旧 index 0 的组件状态（导致显示已删除的内容），
            # 生成一个新的 ID，强制所有组件的 Key 发生变化，从而刷新 UI。
            block['id'] = str(uuid.uuid4())
            
            mark_changed()
            st.rerun()
        else:
            # 只有一个变体，直接删除整个块
            st.session_state.blocks.pop(index)
            mark_changed()
            st.rerun()
    else:
        # 文件块直接删除
        st.session_state.blocks.pop(index)
        mark_changed()
        st.rerun()

def reorder_blocks_by_ids(new_order_ids):
    """根据ID列表重新排序Blocks"""
    current_blocks = {b['id']: b for b in st.session_state.blocks}
    new_blocks = []
    for bid in new_order_ids:
        if bid in current_blocks:
            new_blocks.append(current_blocks[bid])
    # 只有当顺序真正改变且数量一致时才更新，防止数据丢失
    if len(new_blocks) == len(st.session_state.blocks):
        # 简单检查顺序是否不同
        current_ids = [b['id'] for b in st.session_state.blocks]
        if current_ids != new_order_ids:
            st.session_state.blocks = new_blocks
            mark_changed()
            return True
    return False

def auto_save_process():
    """
    自动保存逻辑：
    Streamlit 每次交互都会重跑脚本。
    在脚本末尾检查 needs_save 标记。
    如果有变动，立即保存。这既避免了频繁写入（一次交互只存一次），
    也保证了数据安全（交互结束立刻落盘）。
    """
    if st.session_state.get('needs_save', False):
        save_current_data()

def sync_block_enabled(block_idx, widget_key):
    """同步启用状态"""
    st.session_state.blocks[block_idx]['enabled'] = st.session_state[widget_key]

def sync_block_height(block_idx, widget_key):
    """同步高度"""
    st.session_state.blocks[block_idx]['height'] = st.session_state[widget_key]

def sync_variant_title(block_idx, var_idx, widget_key):
    val = st.session_state[widget_key]
    st.session_state.blocks[block_idx]['variants'][var_idx]['title'] = val

def sync_variant_content(block_idx, var_idx, widget_key):
    val = st.session_state[widget_key]
    st.session_state.blocks[block_idx]['variants'][var_idx]['content'] = val

def sync_file_config(block_idx, field, widget_key):
    """同步文件块的配置(folder, whitelist, blacklist)"""
    st.session_state.blocks[block_idx][field] = st.session_state[widget_key]

def sync_file_setting_radio(block_idx, rel_path, widget_key):
    """同步具体文件的读取模式"""
    st.session_state.blocks[block_idx]['file_settings'][rel_path] = st.session_state[widget_key]

# ==================== 同步回调 ====================
    
def sync_block_enabled(block_idx, widget_key):
    st.session_state.blocks[block_idx]['enabled'] = st.session_state[widget_key]
    mark_changed()

def sync_block_height(block_idx, widget_key):
    st.session_state.blocks[block_idx]['height'] = st.session_state[widget_key]
    mark_changed()

def sync_variant_title(block_idx, var_idx, widget_key):
    val = st.session_state[widget_key]
    st.session_state.blocks[block_idx]['variants'][var_idx]['title'] = val
    mark_changed()

def sync_variant_content(block_idx, var_idx, widget_key):
    val = st.session_state[widget_key]
    st.session_state.blocks[block_idx]['variants'][var_idx]['content'] = val
    mark_changed()

def sync_file_config(block_idx, field, widget_key):
    st.session_state.blocks[block_idx][field] = st.session_state[widget_key]
    mark_changed()

def sync_file_setting_radio(block_idx, rel_path, widget_key):
    st.session_state.blocks[block_idx]['file_settings'][rel_path] = st.session_state[widget_key]
    mark_changed()