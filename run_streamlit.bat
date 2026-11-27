@echo off
set STREAMLIT_HOME=%~dp0\.streamlit
"%~dp0venv\Scripts\streamlit.exe" run app.py
