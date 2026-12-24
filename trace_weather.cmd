@echo off
setlocal
cd /d "%~dp0"
set "STUDY_TRACE=1"
python -m pytest -s -q tests/test_api.py::test_chat_runs_the_tool_and_answers
