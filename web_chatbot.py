import streamlit as st
from openai import OpenAI
import os
import streamlit as st
from ddgs import DDGS

# 优先使用 Streamlit Cloud 的 secrets，本地回退到 .env
try:
    api_key = st.secrets["DEEPSEEK_API_KEY"]
except Exception:
    from dotenv import load_dotenv
    load_dotenv()
    api_key = os.getenv("DEEPSEEK_API_KEY")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.deepseek.com"
)

# ---------- 工具函数 ----------
def generate_search_query(user_question):
    """让模型把口语问题转成搜索关键词"""
    response = client.chat.completions.create(
        model="deepseek-v4-pro",
        max_tokens=50,
        messages=[
            {"role": "system", "content": "你是一个搜索关键词优化器。把用户的问题转成最适合搜索引擎的关键词（中文，简短，准确）。只输出关键词，不要解释。"},
            {"role": "user", "content": user_question}
        ]
    )
    return response.choices[0].message.content.strip()

def search_web(query):
    """用 DuckDuckGo 搜索并返回前3条结果摘要"""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=3))
            if not results:
                return "未找到相关结果"
            return "\n".join(
                [f"- {r['title']}: {r['body']}" for r in results]
            )
    except Exception as e:
        return f"搜索出错: {e}"

# ---------- 网页界面 ----------
st.set_page_config(page_title="AI 联网助手", page_icon="🤖")
st.title("🤖 我的 AI 助手（可联网）")
st.caption("由 DeepSeek 驱动 · 可选联网搜索模式")

# 侧边栏：联网开关
with st.sidebar:
    st.header("⚙️ 设置")
    use_search = st.toggle("启用联网搜索", value=True, help="开启后，AI 会先搜索网络再回答。")
    if st.button("🗑️ 清空对话"):
        st.session_state.messages = []
        st.rerun()

# 初始化对话历史
if "messages" not in st.session_state:
    st.session_state.messages = []

# 显示历史消息
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 用户输入
if prompt := st.chat_input("问我任何问题，联网搜索会找到最新信息…"):
    # 显示用户消息
    st.chat_message("user").markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    # 如果需要联网搜索
    search_info = ""
    if use_search:
        with st.spinner("🔍 正在搜索网络…"):
            optimized_query = generate_search_query(prompt)
            st.info(f"搜索关键词：{optimized_query}")
            search_results = search_web(optimized_query)
            search_info = f"\n\n【以下是从网络搜索到的实时信息，请根据这些内容回答用户的问题】\n{search_results}"
            with st.expander("查看搜索结果"):
                st.text(search_results)

    # 构建发送给模型的消息（系统提示 + 历史对话）
    system_content = "你是一个智能助手，请根据提供的资料或你的知识回答问题。" + search_info
    messages_for_api = [{"role": "system", "content": system_content}] + st.session_state.messages

    # 调用 DeepSeek 生成回答
    with st.chat_message("assistant"):
        with st.spinner("思考中…"):
            try:
                response = client.chat.completions.create(
                    model="deepseek-v4-pro",
                    max_tokens=800,
                    messages=messages_for_api
                )
                reply = response.choices[0].message.content
                st.markdown(reply)
                st.session_state.messages.append({"role": "assistant", "content": reply})
            except Exception as e:
                st.error(f"调用 AI 出错: {e}")
