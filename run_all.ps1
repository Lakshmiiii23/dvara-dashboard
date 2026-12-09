# Runs the whole pipeline: generate -> load + profile + build -> tests -> hand check -> diagram
python generate_data.py
python run_pipeline.py
python tests.py
python hand_check.py
python make_diagram.py
Write-Host "Now run:  streamlit run dashboard.py"
