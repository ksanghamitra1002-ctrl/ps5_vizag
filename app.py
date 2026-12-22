import streamlit as st

st.navigation([
    st.Page("calltaker.py", title="New call", default=True),
    st.Page("dashboard.py", title="Control room", url_path="control"),
]).run()
