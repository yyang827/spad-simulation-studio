import streamlit as st

def apply_styles():
    st.markdown("""<style>
    .stApp { background: #f5f6f8; color: #1f2937; }
    .block-container { max-width: 100%; padding-left: 2.5rem; padding-right: 2.5rem; padding-top: 2rem; padding-bottom: 2rem; }
    [data-testid="stHeader"] { background: #f5f6f8; }
    [data-testid="stForm"] { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; padding: 1rem; }
    [data-testid="stExpander"] details { border-color: #e2e8f0; border-radius: 5px; }
    [data-testid="stFormSubmitButton"] button { width: 100%; background: #2563eb; color: #ffffff; border: 1px solid #2563eb; font-weight: 600; }
    [data-testid="stFormSubmitButton"] button:disabled { opacity: .45; }
    [data-testid="stFormSubmitButton"] button:hover:not(:disabled) { background: #1d4ed8; color: #ffffff; }
    [data-testid="stRadio"] [role="radiogroup"]:has(> label) { gap: .6rem; }
    [data-testid="stRadio"] [role="radiogroup"][aria-orientation="horizontal"] > label { background: #fff; border: 1px solid #e2e8f0; border-radius: 6px; padding: .35rem .65rem; }
    [data-testid="stRadio"] [role="radiogroup"][aria-orientation="horizontal"] > label:has(input:checked) { background: #dbeafe; border-color: #2563eb; }
    .studio-empty { background: #fff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 1.5rem; color: #334155; }
    .studio-preview-grid { display: grid; grid-template-columns: repeat(2,minmax(0,1fr)); gap: 12px; }
    .studio-preview-grid span { min-height: 110px; display: grid; place-items: center; background: #f8fafc; border: 1px dashed #cbd5e1; border-radius: 6px; text-align: center; }
    @media(max-width: 700px) { .block-container { padding-left: 1rem; padding-right: 1rem; } }
    hr { border-color: #e2e8f0; }
    </style>""", unsafe_allow_html=True)


def stretch_image(target, image, **kwargs):
    # Older Streamlit releases use an integer/None width and a separate flag.
    import inspect
    default = inspect.signature(st.image).parameters['width'].default
    if isinstance(default, str):
        return target.image(image, width='stretch', **kwargs)
    return target.image(image, use_container_width=True, **kwargs)
