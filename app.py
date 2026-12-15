"""
AI Hiring Agent - Streamlit entry point.
Run:  streamlit run app.py

Defines the sidebar navigation; each page's code lives in views/.
"""
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).parent / "assets"

st.logo(str(ASSETS / "logo.svg"), icon_image=str(ASSETS / "icon.svg"), size="large")

nav = st.navigation({
    "Overview": [
        st.Page("views/0_Dashboard.py", title="Dashboard", icon=":material/space_dashboard:",
                default=True),
    ],
    "Hiring pipeline": [
        st.Page("views/1_Upload_and_Score.py", title="Upload & Score", icon=":material/upload_file:"),
        st.Page("views/2_HR_Review.py", title="HR Review", icon=":material/how_to_reg:"),
        st.Page("views/3_Interviews.py", title="Interviews", icon=":material/event:"),
        st.Page("views/4_Offer_Letters.py", title="Offer Letters", icon=":material/mail:"),
    ],
})
nav.run()
