import streamlit as st
from openai import OpenAI
import PyPDF2
from docx import Document
import openpyxl
import io
import os

# ページ設定
st.set_page_config(
    page_title="文書チャットボット",
    page_icon="📚",
    layout="wide"
)

# タイトル
st.title("📚 文書質問応答チャットボット")
st.markdown("文書ファイルをアップロードして、その内容について質問してください。")

# サイドバーでAPIキー入力とファイルアップロード
with st.sidebar:
    st.header("設定")
    
    # APIキー入力
    api_key = st.text_input(
        "OpenAI APIキー",
        type="password",
        help="OpenAI APIを使用するためのAPIキーを入力してください"
    )
    
    st.divider()
    
    # ファイルアップロード
    st.header("文書アップロード")
    uploaded_file = st.file_uploader(
        "文書ファイルを選択",
        type=["txt", "pdf", "docx", "xlsx"],
        help="対応形式: TXT, PDF, DOCX, XLSX"
    )
    
    if uploaded_file:
        st.success(f"✅ {uploaded_file.name} をアップロードしました")
        file_size = len(uploaded_file.getvalue()) / 1024
        st.info(f"ファイルサイズ: {file_size:.2f} KB")


def extract_text_from_txt(file):
    """テキストファイルから内容を抽出"""
    return file.getvalue().decode("utf-8")


def extract_text_from_pdf(file):
    """PDFファイルから内容を抽出"""
    pdf_reader = PyPDF2.PdfReader(io.BytesIO(file.getvalue()))
    text = ""
    for page in pdf_reader.pages:
        text += page.extract_text() + "\n"
    return text


def extract_text_from_docx(file):
    """Wordファイルから内容を抽出"""
    doc = Document(io.BytesIO(file.getvalue()))
    text = ""
    for paragraph in doc.paragraphs:
        text += paragraph.text + "\n"
    return text


def extract_text_from_xlsx(file):
    """Excelファイルから内容を抽出"""
    workbook = openpyxl.load_workbook(io.BytesIO(file.getvalue()))
    text = ""
    for sheet_name in workbook.sheetnames:
        sheet = workbook[sheet_name]
        text += f"\n=== シート: {sheet_name} ===\n"
        for row in sheet.iter_rows(values_only=True):
            row_text = "\t".join([str(cell) if cell is not None else "" for cell in row])
            text += row_text + "\n"
    return text


def extract_document_content(file):
    """ファイルタイプに応じて内容を抽出"""
    file_extension = file.name.split(".")[-1].lower()
    
    try:
        if file_extension == "txt":
            return extract_text_from_txt(file)
        elif file_extension == "pdf":
            return extract_text_from_pdf(file)
        elif file_extension == "docx":
            return extract_text_from_docx(file)
        elif file_extension == "xlsx":
            return extract_text_from_xlsx(file)
        else:
            return None
    except Exception as e:
        st.error(f"ファイルの読み込み中にエラーが発生しました: {str(e)}")
        return None


# セッションステートの初期化
if "messages" not in st.session_state:
    st.session_state.messages = []

if "document_content" not in st.session_state:
    st.session_state.document_content = None

if "document_name" not in st.session_state:
    st.session_state.document_name = None

# ファイルがアップロードされたら内容を抽出
if uploaded_file:
    # ファイルが変更された場合、チャット履歴をリセット
    if st.session_state.document_name != uploaded_file.name:
        st.session_state.messages = []
        st.session_state.document_name = uploaded_file.name
        
        with st.spinner("文書を読み込んでいます..."):
            content = extract_document_content(uploaded_file)
            if content:
                st.session_state.document_content = content
                st.success("✅ 文書の読み込みが完了しました！")
            else:
                st.error("❌ 文書の読み込みに失敗しました。")

# メインエリア
if not api_key:
    st.warning("⚠️ サイドバーからOpenAI APIキーを入力してください。")
elif not uploaded_file:
    st.info("📄 サイドバーから文書ファイルをアップロードしてください。")
else:
    # チャット履歴を表示
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    
    # ユーザー入力
    if prompt := st.chat_input("文書について質問してください..."):
        # ユーザーメッセージを追加
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # アシスタントの応答を生成
        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            
            try:
                # OpenAI APIを呼び出し
                client = OpenAI(api_key=api_key)
                
                # システムプロンプトに文書内容を含める
                system_message = f"""以下は、ユーザーがアップロードした文書の内容です。
この文書の内容に基づいて、ユーザーの質問に正確に答えてください。

<document>
{st.session_state.document_content}
</document>

文書の内容に基づいて回答し、必要に応じて具体的な引用や参照を含めてください。
文書に記載されていない情報については、「この文書には記載されていません」と明確に伝えてください。"""
                
                # 会話履歴を構築
                messages = [{"role": "system", "content": system_message}]
                for msg in st.session_state.messages:
                    messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })
                
                # ストリーミングレスポンス
                full_response = ""
                stream = client.chat.completions.create(
                    model="gpt-4o",
                    messages=messages,
                    stream=True,
                    max_tokens=4096
                )
                
                for chunk in stream:
                    if chunk.choices[0].delta.content is not None:
                        full_response += chunk.choices[0].delta.content
                        message_placeholder.markdown(full_response + "▌")
                
                message_placeholder.markdown(full_response)
                
                # アシスタントの応答を履歴に追加
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": full_response
                })
                
            except Exception as e:
                st.error(f"エラーが発生しました: {str(e)}")

# フッター
st.divider()
st.markdown("""
### 使い方
1. サイドバーからOpenAI APIキーを入力してください
2. 質問したい文書ファイルをアップロードしてください（対応形式: TXT, PDF, DOCX, XLSX）
3. 文書の内容について自由に質問してください

**注意**: APIキーは安全に管理してください。このアプリケーションではAPIキーはセッション内でのみ使用されます。
""")
