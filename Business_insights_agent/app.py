import os
import io
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt

from backend.agent import build_agent
from backend.loader import load_and_index_files, collect_csv_frames


st.set_page_config(page_title="Business Insight Agent", page_icon="💼", layout="wide")


try:
    from streamlit_mic_recorder import mic_recorder
    MIC_AVAILABLE = True
except Exception:
    MIC_AVAILABLE = False


if "chat_agent" not in st.session_state:
    st.session_state.chat_agent = None
if "history" not in st.session_state:
    st.session_state.history = []
if "csv_df" not in st.session_state:
    st.session_state.csv_df = None


st.markdown("""
<style>
/* User message (right side - blue bubble) */
.user-bubble {
    background: #000; /* Soft blue like ChatGPT */
    padding: 20px;
    border-radius: 12px;
    margin: 8px 0;
    max-width: 75%;
    margin-left: auto;
    border: 1px solid #b4d7f7;
    box-shadow: 0px 2px 5px rgba(0,0,0,0.05);
    font-family: 'Segoe UI', sans-serif;
}

/* Bot message (left side - clean grey bubble) */
.bot-bubble {
    background: #000 /* Light grey bubble */
    padding: 30px;
    border-radius: 12px;
    margin: 8px 0;
    max-width: 75%;
    border: 1px solid #e0e0e0;
    box-shadow: 0px 2px 5px rgba(0,0,0,0.05);
    font-family: 'Segoe UI', sans-serif;
}

/* Optional: Slightly tint app background */
.main {
    background-color: #f5f7fb;
}

/* Optional: Smooth fonts */
body, .stMarkdown, .stTextInput {
    font-family: 'Segoe UI', 'Roboto', sans-serif;
}
</style>

""", unsafe_allow_html=True)


st.title("💼 Business Insight Agent")
st.caption("Upload **PDFs/CSVs**, explore a dashboard, auto-generate charts, and chat for insights. Powered by Cohere + Chroma.")


st.sidebar.header("📁 Upload Documents")
uploaded_files = st.sidebar.file_uploader(
    "Upload PDF and/or CSV files", type=["pdf", "csv"], accept_multiple_files=True
)

reset_collection = st.sidebar.checkbox("Reset knowledge base on upload", value=True,
                                       help="If enabled, clears the existing Chroma collection before indexing new files.")
index_btn = st.sidebar.button("Index Files")


if index_btn:
    if not uploaded_files:
        st.sidebar.warning("Please select at least one file to index.")
    else:

        os.makedirs("sample_data", exist_ok=True)
        saved_paths = []
        for uf in uploaded_files:
            p = os.path.join("sample_data", uf.name)
            with open(p, "wb") as f:
                f.write(uf.getbuffer())
            saved_paths.append(p)


        st.session_state.csv_df = collect_csv_frames(saved_paths)


        with st.spinner("Indexing files into ChromaDB..."):
            load_and_index_files(saved_paths, reset_collection=reset_collection)
        st.sidebar.success("✅ Indexed into ChromaDB")


        st.session_state.chat_agent = build_agent()
        st.sidebar.success("🤖 Agent is ready!")


tab1, tab2, tab3, tab4 = st.tabs(["📊 Dashboard", "📈 Charts", "💬 Chat", "⬇️ Export"])


with tab1:
    st.markdown("### 📊 Business Dashboard")
    if st.session_state.csv_df is None or st.session_state.csv_df.empty:
        st.info("Upload CSV(s) and click **Index Files** to populate the dashboard.")
    else:
        df = st.session_state.csv_df.copy()


        month_col = next((c for c in df.columns if c.lower() in ["month", "date", "period"]), None)
        revenue_col = next((c for c in df.columns if "revenue" in c.lower() or "sales" in c.lower()), None)
        profit_col = next((c for c in df.columns if "profit" in c.lower()), None)
        product_col = next((c for c in df.columns if "product" in c.lower() or "item" in c.lower()), None)
        region_col = next((c for c in df.columns if "region" in c.lower() or "city" in c.lower() or "state" in c.lower()), None)


        kpi_cols = st.columns(4)
        with kpi_cols[0]:
            if revenue_col and pd.api.types.is_numeric_dtype(pd.to_numeric(df[revenue_col], errors="coerce")):
                total_rev = pd.to_numeric(df[revenue_col], errors="coerce").sum()
                st.metric("Total Revenue", f"{total_rev:,.0f}")
            else:
                st.metric("Total Revenue", "—")
                st.caption("Add/rename a revenue column to see totals.")
        with kpi_cols[1]:
            if profit_col and pd.api.types.is_numeric_dtype(pd.to_numeric(df[profit_col], errors="coerce")):
                total_profit = pd.to_numeric(df[profit_col], errors="coerce").sum()
                st.metric("Total Profit", f"{total_profit:,.0f}")
            else:
                st.metric("Total Profit", "—")
        with kpi_cols[2]:
            if product_col:
                top_prod = (
                    df.groupby(product_col)[revenue_col].apply(lambda s: pd.to_numeric(s, errors="coerce").sum()).sort_values(ascending=False).index[0]
                    if revenue_col else df[product_col].mode().iat[0]
                )
                st.metric("Top Product", str(top_prod))
            else:
                st.metric("Top Product", "—")
        with kpi_cols[3]:
            if region_col:
                top_region = (
                    df.groupby(region_col)[revenue_col].apply(lambda s: pd.to_numeric(s, errors="coerce").sum()).sort_values(ascending=False).index[0]
                    if revenue_col else df[region_col].mode().iat[0]
                )
                st.metric("Top Region", str(top_region))
            else:
                st.metric("Top Region", "—")

        st.markdown("---")
        st.markdown("#### Raw Data")
        st.dataframe(df, use_container_width=True)


with tab2:
    st.markdown("### 📈 Quick Charts")

    if st.session_state.csv_df is None or st.session_state.csv_df.empty:
        st.info("Upload CSV(s) and click **Index Files** to enable charts.")
    else:
        df = st.session_state.csv_df.copy()


        cols = list(df.columns)
        x = st.selectbox("X-axis", cols)
        y = st.selectbox("Y-axis (numeric)", cols)


        df[y] = df[y].replace({',':''}, regex=True)
        df[y] = pd.to_numeric(df[y], errors='coerce')

        if df[y].isnull().all():
            st.error(f"❌ '{y}' column is not numeric. Please choose a numeric column.")
        else:
            chart_type = st.radio("Chart Type", ["Line", "Bar"], horizontal=True)
            show_btn = st.button("Generate Chart")

            if show_btn:
                st.write(f"**{chart_type} chart of {y} by {x}**")
                chart_df = df.dropna(subset=[x, y])

                if chart_type == "Line":
                    st.line_chart(chart_df.set_index(x)[y])
                else:
                    st.bar_chart(chart_df.set_index(x)[y])


with tab3:
    st.markdown("### 💬 Voice + Text Chat")

    if st.session_state.chat_agent is None:
        st.info("Please upload and index PDF/CSV files first.")
    else:
        st.write("🎙️ **Voice Input** (Optional)")


        audio = mic_recorder(
            start_prompt="🎤 Start Recording",
            stop_prompt="⏹ Stop Recording",
            key="voice_input",
            format="wav"
        )


        if audio is None:
            st.info("🔴 Not recording — Click **Start Recording** to speak.")
        else:
            st.success("✅ Voice recorded successfully!")


        voice_text = None
        if audio and "text" in audio and audio["text"]:
            voice_text = audio["text"]
            st.info(f"🗣️ **You said:** _{voice_text}_")


        query = st.text_input("Type or edit your question:", value=voice_text or "")

        if st.button("Generate Insights") and query.strip():
            with st.spinner("🤖 Thinking..."):
                response = st.session_state.chat_agent({"question": query})
                answer = response.get("answer", response)


            st.session_state.history.append((query, answer))


        for q, a in reversed(st.session_state.history):
            st.markdown(f"<div class='user-bubble'><b>🧑 You:</b><br>{q}</div>", unsafe_allow_html=True)
            st.markdown(f"<div class='bot-bubble'><b>🤖 Agent:</b><br>{a}</div>", unsafe_allow_html=True)


with tab4:
    st.markdown("### ⬇️ Export Your Session")


    if st.session_state.history:
        chat_df = pd.DataFrame(st.session_state.history, columns=["question", "answer"])
        csv_bytes = chat_df.to_csv(index=False).encode("utf-8")
        st.download_button("Download Chat (CSV)", data=csv_bytes, file_name="chat_export.csv", mime="text/csv")


        try:
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet

            buf = io.BytesIO()
            doc = SimpleDocTemplate(buf, pagesize=A4)
            styles = getSampleStyleSheet()
            story = []
            story.append(Paragraph("Business Insight Agent - Chat Export", styles["Title"]))
            story.append(Spacer(1, 12))
            for q, a in st.session_state.history:
                story.append(Paragraph(f"<b>You:</b> {q}", styles["Normal"]))
                story.append(Paragraph(f"<b>Agent:</b> {a}", styles["Normal"]))
                story.append(Spacer(1, 10))
            doc.build(story)
            st.download_button("Download Chat (PDF)", data=buf.getvalue(), file_name="chat_export.pdf", mime="application/pdf")
        except Exception as e:
            st.caption(f"PDF export unavailable ({e}). Install reportlab for PDF export.")

    else:
        st.info("No chat yet. Ask a question in the Chat tab to enable export.")


    if st.session_state.csv_df is not None and not st.session_state.csv_df.empty:
        csv_all = st.session_state.csv_df.to_csv(index=False).encode("utf-8")
        st.download_button("Download Merged CSV Data", data=csv_all, file_name="merged_data.csv", mime="text/csv")
    else:
        st.caption("Upload CSV(s) and index to export merged CSV.")
