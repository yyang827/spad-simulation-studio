import streamlit as st

def apply_styles():
    st.markdown("""<style>
    .stApp { background: #f5f6f8; color: #1f2937; }
    .block-container { max-width: 1600px; padding-top: 2rem; padding-bottom: 2rem; }
    [data-testid="stHeader"] { background: #f5f6f8; }
    [data-testid="stForm"] { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; padding: 1rem; }
    [data-testid="stExpander"] details { border-color: #e2e8f0; border-radius: 5px; }
    [data-testid="stFormSubmitButton"] button { width: 100%; background: #2563eb; color: #ffffff; border: 1px solid #2563eb; font-weight: 600; }
    [data-testid="stFormSubmitButton"] button:disabled { opacity: .45; }
    [data-testid="stFormSubmitButton"] button:hover:not(:disabled) { background: #1d4ed8; color: #ffffff; }
    hr { border-color: #e2e8f0; }
    </style>""", unsafe_allow_html=True)
