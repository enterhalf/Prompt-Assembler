import streamlit as st
import os
import utils
import time
from codes import parse_code_smart
from streamlit_sortables import sort_items
import pyperclip

st.set_page_config(layout="wide", page_title="Prompt Assembler")
st.markdown("<div id='top-anchor'></div>", unsafe_allow_html=True)

# ==========================================
# 界面逻辑
# ==========================================

utils.init_session()

with st.sidebar:
    tab_conf, tab_toc = st.tabs(["📂 配置文件", "📌 工作台"])
    
    # ----------------------------------
    # Tab 1: 配置文件管理
    # ----------------------------------
    with tab_conf:
        files = utils.load_file_list()
        
        # 0. 容错处理：确保当前选中的文件存在（防止删除后报错）
        if st.session_state.current_file not in files and files:
            st.session_state.current_file = files[0]
            st.session_state.blocks = utils.load_config(files[0])
            st.session_state.last_saved_content = utils.json.dumps(st.session_state.blocks, sort_keys=True)
        
        # 1. 文件选择列表
        curr_index = files.index(st.session_state.current_file) if st.session_state.current_file in files else 0
        selected_file = st.radio("选择配置", files, index=curr_index)
        
        # 切换逻辑 (优化：切换前保存旧文件)
        if selected_file != st.session_state.current_file:
            # === 保存旧文件 ===
            if st.session_state.get('needs_save', False):
                utils.save_current_data()
            # ===================
            
            st.session_state.current_file = selected_file
            st.session_state.blocks = utils.load_config(selected_file)
            st.session_state.needs_save = False  # 切换后重置标记
            # 更新对比快照(虽然现在主要依赖needs_save，但保留以备不时之需)
            st.session_state.last_saved_content = utils.json.dumps(st.session_state.blocks, sort_keys=True) 
            st.rerun()

        st.divider()
        
        # 2. 保存按钮
        if st.button("💾 保存当前配置", type="primary", use_container_width=True):
            utils.save_config(st.session_state.current_file, st.session_state.blocks)
            st.session_state.last_saved_content = utils.json.dumps(st.session_state.blocks, sort_keys=True)
            st.session_state.last_save_time = time.time()
            st.success("保存成功!")

        st.divider()
        
        # 3. 文件管理面板 (折叠)
        with st.expander("🛠️ 文件管理 (新建/重命名/副本/删除)", expanded=True):
            
            # --- 新建 ---
            c_new_1, c_new_2 = st.columns([3, 1])
            new_name = c_new_1.text_input("新建", placeholder="新文件名(无后缀)", label_visibility="collapsed", key="n_name")
            if c_new_2.button("➕", help="新建文件"):
                if new_name:
                    fname = f"{new_name}.json"
                    if fname not in files:
                        utils.save_config(fname, [])
                        st.session_state.current_file = fname
                        st.session_state.blocks = []
                        st.rerun()
                    else:
                        st.error("已存在")

            # --- 重命名 ---
            c_ren_1, c_ren_2 = st.columns([3, 1])
            ren_name = c_ren_1.text_input("重命名", placeholder="重命名(无后缀)", label_visibility="collapsed", key="r_name")
            if c_ren_2.button("✏️", help="重命名当前文件"):
                if ren_name:
                    fname = f"{ren_name}.json"
                    if fname not in files:
                        if utils.rename_config(st.session_state.current_file, fname):
                            st.session_state.current_file = fname
                            st.rerun()
                    else:
                        st.error("已存在")
            
            # --- 副本 ---
            c_dup_1, c_dup_2 = st.columns([3, 1])
            dup_name = c_dup_1.text_input("副本", placeholder="副本名(无后缀)", label_visibility="collapsed", key="c_name")
            if c_dup_2.button("📋", help="创建副本"):
                if dup_name:
                    fname = f"{dup_name}.json"
                    if fname not in files:
                        if utils.duplicate_config(st.session_state.current_file, fname):
                            st.success(f"已创建副本: {fname}")
                            time.sleep(0.5)
                            st.rerun()
                    else:
                        st.error("已存在")

            st.markdown("---")
            
            # --- 删除 ---
            # 使用 Popover 避免误触
            with st.popover("🗑️ 删除当前文件", use_container_width=True):
                st.warning(f"确定要删除 `{st.session_state.current_file}` 吗？")
                if st.button("💥 确认删除", type="primary", use_container_width=True):
                    if len(files) > 1:
                        if utils.delete_config(st.session_state.current_file):
                            # 删除后自动切换到列表中的第一个文件
                            remaining = [f for f in files if f != st.session_state.current_file]
                            st.session_state.current_file = remaining[0]
                            st.session_state.blocks = utils.load_config(remaining[0])
                            st.rerun()
                    else:
                        st.error("无法删除最后一个文件")

    # ----------------------------------
    # Tab 2: 大纲与操作
    # ----------------------------------
    with tab_toc:
        # --- 生成并复制按钮 ---
        if st.button("🚀 生成&复制Prompt", type="primary", use_container_width=True):
            final_prompt = []
            for block in st.session_state.blocks:
                if not block.get('enabled', True):
                    continue

                if block['type'] == 'text':
                    idx = block.get('active_idx', 0)
                    if block['variants']:
                        # 从字典获取 content
                        var_item = block['variants'][idx]
                        # 兼容性防御：确保是字典
                        content = var_item.get('content', '') if isinstance(var_item, dict) else str(var_item)
                        final_prompt.append(content)
                
                elif block['type'] == 'file':
                    # 文件块生成逻辑
                    folder = block.get('folder', '')
                    settings = block.get('file_settings', {})
                    found_files = utils.scan_files(folder, block.get('whitelist', ''), block.get('blacklist', ''))
                    
                    for rel_path in found_files:
                        mode = settings.get(rel_path, '部分')
                        if mode == '禁用': continue
                        
                        full_path = os.path.join(folder, rel_path)
                        final_prompt.append(f"### File: {rel_path}")
                        
                        if mode == '名称':
                            final_prompt.append("(Content Omitted)\n")
                            continue
                            
                        content = utils.get_file_content(full_path)
                        _, ext = os.path.splitext(rel_path)
                        lang = ext.replace('.', '')
                        
                        if mode == '部分':
                            content = parse_code_smart(content, ext=ext)
                        final_prompt.append(f"```{lang}\n{content}\n```\n")

            result_text = "\n\n".join(final_prompt)
            pyperclip.copy(result_text)
            st.session_state.last_generated_result = result_text
            st.success("已生成! 请在右侧查看")

        st.divider()

        st.caption("添加内容块")
        c_add_txt, c_add_file = st.columns(2)
        c_add_txt.button("📑 Text", on_click=utils.add_text_block, use_container_width=True)
        c_add_file.button("🗂️ File", on_click=utils.add_file_block, use_container_width=True)

        st.divider()
        st.caption(f"大纲 (拖拽排序) - 共 {len(st.session_state.blocks)} 项")
        
        toc_labels = []
        toc_map = {} 

        for i, block in enumerate(st.session_state.blocks):
            title = ""
            if block['type'] == 'text':
                idx = block.get('active_idx', 0)
                # 大纲显示逻辑
                if block['variants']:
                    var_item = block['variants'][idx]
                    # 优先显示标题，没有标题显示内容摘要
                    v_title = var_item.get('title', '')
                    v_content = var_item.get('content', '')
                    
                    if v_title:
                        title = f"📝 {v_title}"
                    else:
                        lines = [l for l in v_content.split('\n') if l.strip()]
                        t = lines[0] if lines else "Empty Text"
                        title = f"📝 {t[:15]}..." 
                else:
                    title = "📝 Empty"
            elif block['type'] == 'file':
                path = block.get('folder', '')
                name = os.path.basename(path) if path else "Unset"
                title = f"📂 {name}"
            
            unique_label = f"{i+1}. {title}"
            toc_labels.append(unique_label)
            toc_map[unique_label] = block['id']

        sorted_labels = sort_items(toc_labels, direction="vertical")
        
        new_order_ids = [toc_map[label] for label in sorted_labels]
        if utils.reorder_blocks_by_ids(new_order_ids):
            st.rerun()

        st.markdown("---")
        st.caption("点击跳转:")
        for label in toc_labels:
            bid = toc_map[label]
            st.markdown(f"[{label}](#block-{bid})")

# ==========================================
# 主区域
# ==========================================

st.title(f"🛠️ 提示词组合器: {st.session_state.current_file}")

# --- 结果展示区域 ---
# 无论是否有内容，Container 始终渲染，减少布局跳动
with st.container(border=True, height=800):
    # 使用 empty 占位，方便动态刷新
    result_area = st.empty()
    
    if 'last_generated_result' in st.session_state and st.session_state.last_generated_result:
        # 如果有结果，显示结果和关闭按钮
        with result_area.container():
            st.code(st.session_state.last_generated_result, language="markdown")
    else:
        # 如果没有结果，显示简短提示，保持上方区域存在感但不占太多空间
        result_area.caption("点击左侧 '🚀 生成&复制Prompt' 按钮，结果将显示在这里。")

st.divider()

# --- 渲染块列表 ---
for i, block in enumerate(st.session_state.blocks):
    # HTML 锚点
    st.markdown(f"<div id='block-{block['id']}'></div>", unsafe_allow_html=True)
    
    col_check, col_content = st.columns([0.5, 12])
    
    with col_check:
        st.write("") # Spacer
        st.write("") 
        # 使用 on_change 实时同步 enabled 状态
        chk_key = f"chk_{block['id']}"
        st.checkbox("Enable", 
                    value=block.get('enabled', True), 
                    key=chk_key, 
                    label_visibility="collapsed",
                    on_change=utils.sync_block_enabled,
                    args=(i, chk_key))

    with col_content:
        container_border = True
        
        with st.container(border=container_border):
            if not block.get('enabled', True):
                st.caption("🚫 此块已禁用，不参与生成")
        # ================= TEXT BLOCK =================
            if block['type'] == 'text':
                current_var_idx = block.get('active_idx', 0)
                if current_var_idx >= len(block['variants']):
                    current_var_idx = 0
                    block['active_idx'] = 0

                total_vars = len(block['variants'])
                
                # 获取当前变体对象
                current_variant_obj = block['variants'][current_var_idx]
                
                # 获取标题和内容
                current_title_input = current_variant_obj.get('title', '')
                current_content_val = current_variant_obj.get('content', '')
                
                # 计算显示的 Label
                first_few_words = current_content_val.strip()[:10].replace('\n', ' ')
                display_label = current_title_input if current_title_input else (first_few_words if first_few_words else "Empty")
                
                row1_col1, row1_col2 = st.columns([8, 2])
                
                # --- 左侧：变体管理 ---
                with row1_col1:
                    sub_cols = st.columns([2, 2] + [1] * total_vars + [0.5])
                    
                    sub_cols[0].markdown(f"**📌 {display_label}**")
                    
                    # 标题输入框
                    ti_key = f"ti_{block['id']}_{current_var_idx}"
                    sub_cols[1].text_input("Title", 
                                          value=current_title_input, 
                                          key=ti_key, 
                                          label_visibility="collapsed", 
                                          placeholder="标题",
                                          on_change=utils.sync_variant_title,
                                          args=(i, current_var_idx, ti_key))
                    
                    # 变体切换按钮
                    for v_i in range(total_vars):
                        # [修改] 遍历获取按钮文本
                        v_obj = block['variants'][v_i]
                        v_t = v_obj.get('title', '')
                        v_c = v_obj.get('content', '')
                        
                        if not v_t:
                            if v_c.strip():
                                first_line = v_c.split('\n')[0].strip()
                                v_txt = (first_line[:10] + '..') if len(first_line) > 10 else first_line
                            else:
                                v_txt = f"Var {v_i+1}"
                        else:
                            v_txt = v_t
                        
                        b_type = "primary" if v_i == current_var_idx else "secondary"
                        if sub_cols[2 + v_i].button(v_txt, key=f"btn_var_{block['id']}_{v_i}", type=b_type, use_container_width=True):
                            utils.set_active_variant(i, v_i)
                            st.rerun()

                    if sub_cols[2 + total_vars].button("➕", key=f"add_v_{block['id']}", help="新增变体"):
                        utils.add_new_variant(i)
                        st.rerun()

                # --- 右侧：通用操作 ---
                with row1_col2:
                    rc1, rc2, rc3, rc4 = st.columns(4)
                    
                    with rc1.popover("↕️", help="高度"):
                        current_h = block.get('height', 150)
                        h_key = f"h_set_{block['id']}"
                        st.number_input("px", 
                                        value=current_h, 
                                        step=50, min_value=50, 
                                        key=h_key,
                                        on_change=utils.sync_block_height,
                                        args=(i, h_key))
                            
                    rc2.button("⬆", key=f"up_{block['id']}", on_click=utils.move_block, args=(i, -1), disabled=(i==0))
                    rc3.button("⬇", key=f"down_{block['id']}", on_click=utils.move_block, args=(i, 1), disabled=(i==len(st.session_state.blocks)-1))
                    rc4.button("🗑️", key=f"del_{block['id']}", type="primary", on_click=utils.handle_smart_delete, args=(i,))

                # --- 文本区域 ---
                current_height = block.get('height', 150)
                
                # 使用从对象中获取的 content
                txt_key = f"txt_{block['id']}_{current_var_idx}"
                st.text_area("Content", 
                             value=current_content_val, 
                             height=current_height,
                             key=txt_key, 
                             label_visibility="collapsed",
                             on_change=utils.sync_variant_content,
                             args=(i, current_var_idx, txt_key))
                
        # ================= FILE BLOCK =================
            elif block['type'] == 'file':
                f_row1, f_row2 = st.columns([10, 2])
                
                with f_row1:
                    st.markdown(f"**📂 {i+1}. 文件读取**")
                    col_p1, col_p2 = st.columns(2)
                    
                    # 文件夹路径同步
                    p_key = f"path_{block['id']}"
                    st.text_input("文件夹路径", 
                                  value=block.get('folder', ''), 
                                  key=p_key,
                                  on_change=utils.sync_file_config,
                                  args=(i, 'folder', p_key))
                                  
                    # 白名单同步
                    w_key = f"white_{block['id']}"
                    st.text_input("白名单后缀", 
                                  value=block.get('whitelist', '.cs'), 
                                  key=w_key,
                                  on_change=utils.sync_file_config,
                                  args=(i, 'whitelist', w_key))
                    
                with f_row2:
                    frc1, frc2, frc3 = st.columns(3)
                    frc1.button("⬆", key=f"up_{block['id']}", on_click=utils.move_block, args=(i, -1), disabled=(i==0))
                    frc2.button("⬇", key=f"down_{block['id']}", on_click=utils.move_block, args=(i, 1), disabled=(i==len(st.session_state.blocks)-1))
                    frc3.button("🗑️", key=f"del_{block['id']}", type="primary", on_click=utils.handle_smart_delete, args=(i,))

                # 黑名单同步
                b_key = f"black_{block['id']}"
                st.text_input("黑名单", 
                              value=block.get('blacklist', 'bin, obj, .git'), 
                              key=b_key,
                              on_change=utils.sync_file_config,
                              args=(i, 'blacklist', b_key))
                
                if block['folder'] and os.path.exists(block['folder']):
                    found_files = utils.scan_files(block['folder'], block.get('whitelist', '.cs'), block.get('blacklist', ''))
                    
                    st.info(f"扫描到 {len(found_files)} 个文件")
                    with st.expander("文件列表设置", expanded=True):
                        if 'file_settings' not in block: block['file_settings'] = {}
                        for f in sorted(found_files):
                            fc1, fc2 = st.columns([3, 2])
                            fc1.text(f)
                            curr = block['file_settings'].get(f, '部分')
                            
                            # 单选按钮同步
                            r_key = f"r_{block['id']}_{f}"
                            st.radio(f"m_{f}", 
                                     ['全部', '部分', '名称', '禁用'], 
                                     index=['全部', '部分', '名称', '禁用'].index(curr), 
                                     key=r_key, 
                                     horizontal=True, 
                                     label_visibility="collapsed",
                                     on_change=utils.sync_file_setting_radio,
                                     args=(i, f, r_key))

# ==========================================
# Task 1: 自动保存检查
# ==========================================
utils.auto_save_process()

# ==========================================
# Task 5: 悬浮回顶按钮
# ==========================================
st.markdown("""
    <style>
    .floating-top-btn {
        position: fixed;
        bottom: 20px;
        right: 20px;
        background-color: #FF4B4B;
        color: white;
        border: none;
        border-radius: 50%;
        width: 50px;
        height: 50px;
        text-align: center;
        line-height: 50px;
        font-size: 24px;
        cursor: pointer;
        z-index: 9999;
        text-decoration: none;
        box-shadow: 2px 2px 5px rgba(0,0,0,0.3);
    }
    .floating-top-btn:hover {
        background-color: #FF2B2B;
        color: white;
    }
    </style>
    <a href="#top-anchor" class="floating-top-btn" title="回到顶部">⬆</a>
""", unsafe_allow_html=True)