

import importlib


l = importlib.import_module('sample_grid_formula')

print(l.__dict__)

print(l.__compute_graph__)