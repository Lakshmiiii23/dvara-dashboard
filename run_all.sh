#!/usr/bin/env bash
set -e
python generate_data.py && python run_pipeline.py && python tests.py && python hand_check.py && python make_diagram.py
echo "Now run:  streamlit run dashboard.py"
