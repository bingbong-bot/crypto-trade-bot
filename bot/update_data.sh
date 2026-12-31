#!/bin/bash
# Downloads/updates history (safe to re-run daily; resumes where it left off)
cd "$(dirname "$0")"
source .venv/bin/activate
caffeinate -i python download_data.py
