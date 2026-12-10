"""DrugLens AI helper package.

Each module has one job:
  chemistry.py  - reading molecules with RDKit and computing real chemical numbers
  store.py      - loading the files that train.py saved
  predict.py    - turning a molecule into toxicity predictions with trained models
  plots.py      - building the Plotly charts
  labtools.py   - the Lab Tools calculators (formula weight, dilution, solution)
  ui.py         - the look and feel (CSS, header, cards, animations)
"""
